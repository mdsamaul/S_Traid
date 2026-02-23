FROM python:3.11-slim

# System deps: Tesseract OCR + OpenCV libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgl1-mesa-glx \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p media/pdfs media/screenshots staticfiles

RUN python manage.py collectstatic --noinput 2>/dev/null || true
RUN python manage.py migrate --run-syncdb 2>/dev/null || true

EXPOSE 8000

ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=crypto_advisor.settings
ENV DEBUG=False

CMD ["gunicorn", "crypto_advisor.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "120", \
     "--preload"]
