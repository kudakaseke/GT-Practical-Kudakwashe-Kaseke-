# The app uses Python's standard library, so the image needs no package installation.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0

WORKDIR /app
COPY app.py .
COPY database/ database/
COPY Web/ Web/

EXPOSE 8000
CMD ["python", "app.py"]
