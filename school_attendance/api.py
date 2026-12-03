"""
Batch 8: small helpers shared by the new APIViews.

Reply shapes (same keys the existing APIs use):

    success     {"status": "success", "msg": "...", "data": {...}}
    validation  {"status": "error", "msg": "Validation failed.", "errors": {"field": ["..."]}}
    other error {"status": "error", "msg": "...", "errors": {...}?, "data": {...}?}

Services raise ServiceError; views turn it into a reply with `error_response`.
"""
from rest_framework import status as http
from rest_framework.response import Response
from rest_framework.views import APIView

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500


class ServiceError(Exception):
    """A business rule refused the request. status_code: 400 / 403 / 404 / 409."""

    def __init__(self, msg, status_code=http.HTTP_400_BAD_REQUEST, errors=None, data=None):
        super().__init__(msg)
        self.msg = msg
        self.status_code = status_code
        self.errors = errors
        self.data = data


def field_error(field, message, status_code=http.HTTP_400_BAD_REQUEST, msg='Validation failed.'):
    """ServiceError for one field: {"errors": {field: [message]}}."""
    return ServiceError(msg, status_code=status_code, errors={field: [message]})


def not_found(what):
    return ServiceError(f'{what} not found.', status_code=http.HTTP_404_NOT_FOUND)


def success(msg, data=None, status_code=http.HTTP_200_OK):
    return Response({'status': 'success', 'msg': msg, 'data': data if data is not None else {}},
                    status=status_code)


def validation_failed(errors):
    return Response({'status': 'error', 'msg': 'Validation failed.', 'errors': errors},
                    status=http.HTTP_400_BAD_REQUEST)


def error_response(exc):
    body = {'status': 'error', 'msg': exc.msg}
    if exc.errors:
        body['errors'] = exc.errors
    if exc.data is not None:
        body['data'] = exc.data
    return Response(body, status=exc.status_code)


def int_or_none(value):
    """5, "5" -> 5; anything else (None, "", "x", True) -> None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip()
    return int(text) if text.isdigit() else None


def int_list(value):
    """[1, "2"] / "1,2" -> [1, 2]. Anything that is not an id is dropped."""
    if value in (None, ''):
        return []
    if not isinstance(value, (list, tuple)):
        value = str(value).split(',')
    return [i for i in (int_or_none(v) for v in value) if i is not None]


def paginate(queryset, data):
    """
    Database-level pagination for the new list APIs.
    Returns (page_items, meta) with meta = {count, page, page_size, total_pages}.
    """
    page = max(int_or_none(data.get('page')) or 1, 1)
    page_size = min(max(int_or_none(data.get('page_size')) or DEFAULT_PAGE_SIZE, 1), MAX_PAGE_SIZE)
    count = queryset.count()
    start = (page - 1) * page_size
    items = list(queryset[start:start + page_size])
    meta = {'count': count, 'page': page, 'page_size': page_size,
            'total_pages': (count + page_size - 1) // page_size}
    return items, meta


def request_params(request):
    """Body values, falling back to the query string (GET-style filters on POST endpoints)."""
    params = {}
    try:
        body = request.data
    except Exception:  # noqa: BLE001 - unreadable body: query string only
        body = {}
    for key, value in request.query_params.items():
        params[key] = value
    if hasattr(body, 'items'):
        for key in body.keys():
            if hasattr(body, 'getlist'):
                values = body.getlist(key)
                params[key] = values if len(values) > 1 else (values[0] if values else None)
            else:
                params[key] = body.get(key)
    return params


def validated(serializer_class, data, **kwargs):
    """Validated data of a plain Serializer, or ServiceError -> 400 "Validation failed." with field errors."""
    serializer = serializer_class(data=data, **kwargs)
    if not serializer.is_valid():
        raise ServiceError('Validation failed.', errors=serializer.errors)
    return serializer.validated_data


class ServiceAPIView(APIView):
    """
    Batch 8 base view: subclasses implement handle(request); a ServiceError becomes the
    standard error reply. Everything else (permissions, JWT, school scope) is unchanged.
    """

    def post(self, request):
        try:
            return self.handle(request)
        except ServiceError as exc:
            return error_response(exc)

    def handle(self, request):  # pragma: no cover - abstract
        raise NotImplementedError


def list_page(queryset, params, serializer_class, msg, extra=None):
    """Batch 9: paginated list reply {"results": [...], "pagination": {...}} (+ extra keys)."""
    items, meta = paginate(queryset, params)
    data = dict(extra or {})
    data.update({'results': serializer_class(items, many=True).data, 'pagination': meta})
    return success(msg, data)


def list_rows(rows, params, msg, extra=None):
    """Same reply for an already built Python list (reports, merged lists)."""
    page = max(int_or_none(params.get('page')) or 1, 1)
    size = min(max(int_or_none(params.get('page_size')) or DEFAULT_PAGE_SIZE, 1), MAX_PAGE_SIZE)
    data = dict(extra or {})
    data.update({'results': rows[(page - 1) * size: page * size],
                 'pagination': {'count': len(rows), 'page': page, 'page_size': size,
                                'total_pages': (len(rows) + size - 1) // size}})
    return success(msg, data)
