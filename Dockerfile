# Etapa 1: Build do frontend React (Vite + TypeScript + Tailwind)
FROM node:22-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

# Etapa 2: Backend Django + Gunicorn servindo a SPA compilada
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./
COPY --from=frontend-builder /frontend/dist ./frontend/dist

RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh
RUN SECRET_KEY=build-only-key DEBUG=True USE_SQLITE_FOR_TESTS=True python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["/app/entrypoint.sh"]
