"""
Batch 9: shared file helpers for uploads, downloads and report exports.

    validate_upload(file, kinds=('pdf', 'image'), max_mb=5)   -> field-specific ServiceError
    file_download(field_file, filename)                         -> HttpResponse (bytes, private)
    export_response(rows, columns, fmt, filename, title)        -> CSV / XLSX / PDF HttpResponse
    safe_cell(value)                                            -> spreadsheet formula-injection safe

Files are stored with the project's default storage (private S3 in production, see
school_attendance/storage.py). Downloads are streamed by the API after the permission check,
so no public or long-lived URL is ever handed out.
"""
import csv
import io
import os
from datetime import date, datetime
from decimal import Decimal

from django.http import HttpResponse

from .api import ServiceError

SIGNATURES = {
    'pdf': (b'%PDF',),
    'image': (b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff'),
}
EXTENSIONS = {'pdf': ('.pdf',), 'image': ('.png', '.jpg', '.jpeg')}
CONTENT_TYPES = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                 '.csv': 'text/csv', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


def validate_upload(upload, field='file', kinds=('pdf', 'image'), max_mb=5):
    """Extension + size + file signature check. Returns the lower-case extension."""
    if upload is None:
        raise ServiceError('Validation failed.', errors={field: ['A file is required.']})
    name = getattr(upload, 'name', '') or ''
    ext = os.path.splitext(name)[1].lower()
    allowed = tuple(e for kind in kinds for e in EXTENSIONS[kind])
    if ext not in allowed:
        raise ServiceError('Validation failed.', errors={field: [f'Allowed file types: {", ".join(allowed)}.']})
    if upload.size > max_mb * 1024 * 1024:
        raise ServiceError('Validation failed.', errors={field: [f'The file is larger than {max_mb} MB.']})
    head = upload.read(16)
    upload.seek(0)
    kind = 'pdf' if ext == '.pdf' else 'image'
    if not any(head.startswith(sig) for sig in SIGNATURES[kind]):
        raise ServiceError('Validation failed.', errors={field: ['The file content does not match its type.']})
    return ext


def file_download(field_file, filename=None):
    """Stream a stored private file after the caller checked permissions."""
    from .storage import read_file_bytes
    data = read_file_bytes(field_file)
    if data is None:
        raise ServiceError('File not found.', status_code=404)
    name = filename or os.path.basename(field_file.name)
    ext = os.path.splitext(name)[1].lower()
    response = HttpResponse(data, content_type=CONTENT_TYPES.get(ext, 'application/octet-stream'))
    response['Content-Disposition'] = f'attachment; filename="{_ascii(name)}"'
    response['Cache-Control'] = 'private, no-store'
    return response


def bytes_download(data, filename, content_type):
    response = HttpResponse(data, content_type=content_type)
    response['Content-Disposition'] = f'attachment; filename="{_ascii(filename)}"'
    response['Cache-Control'] = 'private, no-store'
    return response


def _ascii(name):
    return ''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in name)[:150] or 'download'


def safe_cell(value):
    """Plain values for CSV / Excel; text that a spreadsheet would run as a formula gets a leading quote."""
    if value is None:
        return ''
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


def rows_to_csv(columns, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in columns])
    for row in rows:
        writer.writerow([safe_cell(row.get(key)) for key, _ in columns])
    return buffer.getvalue().encode('utf-8-sig')


def rows_to_xlsx(columns, rows, title='Report', notes=None):
    from openpyxl import Workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = (title or 'Report')[:31]
    sheet.append([label for _, label in columns])
    for row in rows:
        sheet.append([safe_cell(row.get(key)) for key, _ in columns])
    if notes:
        info = workbook.create_sheet('Instructions')
        for line in notes:
            info.append([safe_cell(line)])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def html_table(columns, rows, title, subtitle=''):
    from django.utils.html import escape
    head = ''.join(f'<th>{escape(label)}</th>' for _, label in columns)
    body = ''.join('<tr>' + ''.join(f'<td>{escape("" if row.get(k) is None else row.get(k))}</td>'
                                    for k, _ in columns) + '</tr>' for row in rows)
    return (f'<html><head><meta charset="utf-8"><style>body{{font-family:sans-serif;font-size:10px}}'
            f'table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #999;padding:3px}}'
            f'th{{background:#eee}}</style></head><body><h2>{escape(title)}</h2><p>{escape(subtitle)}</p>'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></body></html>')


def html_to_pdf(html):
    from weasyprint import HTML
    return HTML(string=html).write_pdf()


def export_response(columns, rows, fmt, filename, title, subtitle=''):
    """columns: [(key, label)], rows: [dict]. fmt: csv | xlsx | pdf."""
    fmt = (fmt or 'csv').lower()
    if fmt == 'csv':
        return bytes_download(rows_to_csv(columns, rows), f'{filename}.csv', 'text/csv; charset=utf-8')
    if fmt == 'xlsx':
        return bytes_download(rows_to_xlsx(columns, rows, title), f'{filename}.xlsx', CONTENT_TYPES['.xlsx'])
    if fmt == 'pdf':
        return bytes_download(html_to_pdf(html_table(columns, rows, title, subtitle)), f'{filename}.pdf',
                              'application/pdf')
    raise ServiceError('Validation failed.', errors={'format': ['Use csv, xlsx or pdf.']})
