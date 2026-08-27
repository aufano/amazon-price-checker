FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    DATABASE_PATH=/data/prices.db \
    HOST=0.0.0.0 \
    PORT=8002

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY templates ./templates
COPY static ./static

RUN mkdir -p /data

EXPOSE 8002

CMD ["uvicorn", "amazon_price_checker.app:app", "--host", "0.0.0.0", "--port", "8002"]
