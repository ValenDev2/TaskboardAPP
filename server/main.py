# main.py - Punto de entrada del servidor
#
# Una sola aplicacion sirve todo:
#   /api/...   la API REST (documentacion interactiva en /api/docs)
#   /healthz   chequeo de salud (lo usan Docker, Render y Kubernetes)
#   /          el frontend (carpeta web/)

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import server.models  # noqa: F401  (registra los modelos para que Base los conozca)
from server.db_migrate import run_migrations
from server.routers import activity, auth, comments, projects, tasks
from server.security_headers import add_security_headers


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Al arrancar, deja la base al dia con las migraciones de Alembic
    run_migrations()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="TaskHUD API",
    description="Sistema de gestion de tareas colaborativo",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


add_security_headers(app)


@app.get("/healthz", tags=["health"])
def healthz():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
# Las rutas de tasks ya incluyen /projects/{id}/tasks y /tasks/{id}
app.include_router(tasks.router, prefix="/api", tags=["tasks"])
app.include_router(comments.router, prefix="/api", tags=["comments"])
app.include_router(activity.router, prefix="/api", tags=["activity"])

# El frontend se monta AL FINAL: si fuera antes, taparia las rutas de arriba.
# html=True hace que "/" sirva index.html.
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
