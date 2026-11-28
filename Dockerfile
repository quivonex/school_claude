# Batch 7: production image (API server, Celery worker and beat all use it).
#   docker build -t school-backend .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# build tools for dlib / face-recognition; libraries for weasyprint (PDF), opencv and pyzbar
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake pkg-config \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libffi-dev shared-mime-info \
        libgl1 libglib2.0-0 libzbar0 \
        fonts-noto-core fonts-noto-extra \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home --uid 1000 app \
    && DJANGO_SECRET_KEY=build-only FILE_STORAGE=local python manage.py collectstatic --noinput \
    && chown -R app:app /app
USER app

EXPOSE 8000
# Workers: 2-4 per CPU core. Timeout 120 s for PDF / report endpoints.
CMD ["gunicorn", "school_attendance.wsgi:application", "--bind", "0.0.0.0:8000", \
     "--workers", "4", "--threads", "2", "--timeout", "120", "--access-logfile", "-"]
