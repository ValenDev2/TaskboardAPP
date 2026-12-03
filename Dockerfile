# Dockerfile (API + frontend en una sola imagen)
#
# Multi-stage: la primera etapa instala las dependencias y la segunda
# copia solo el resultado. La imagen final queda mas chica.

# --- Etapa 1: instalar dependencias en un entorno virtual ---
FROM python:3.12-slim AS builder

WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Se copia primero solo el archivo de dependencias: Docker cachea esta capa
# y no reinstala todo cada vez que cambia el codigo.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Etapa 2: imagen final ---
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Usuario sin privilegios: si alguien vulnera la app, no es root dentro del contenedor
RUN useradd --create-home --uid 1000 appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY server ./server
COPY web ./web
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations

USER appuser
EXPOSE 8000

# Docker usa esto para saber si el contenedor esta sano
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:%s/healthz' % os.environ.get('PORT', '8000'))" || exit 1

# Render (y otros) inyectan la variable PORT; si no existe se usa 8000.
# 0.0.0.0 hace que el puerto sea accesible desde fuera del contenedor.
CMD ["sh", "-c", "uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
