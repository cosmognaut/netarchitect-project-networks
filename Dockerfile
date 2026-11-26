FROM python:3.11-slim

WORKDIR /app
COPY . /app

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["sh", "-c", "python3 -m netarchitect serve --host 0.0.0.0 --port ${PORT:-8000}"]
