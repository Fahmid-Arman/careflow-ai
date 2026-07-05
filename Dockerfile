# CareFlow AI backend image (portfolio/dev Docker Compose setup).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Migrations run in the compose command before this starts; see
# docker-compose.yml. Secrets come from environment variables, never the image.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
