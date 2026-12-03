# main.py - Punto de entrada del servidor
#
# Una sola aplicacion sirve todo:
#   /api/...   la API REST (documentacion interactiva en /api/docs)
#   /healthz   chequeo de salud (lo usan Docker, Render y Kubernetes)
#   /          el frontend (carpeta web/)

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from server.database import engine, Base
import server.models  # noqa: F401  (registra los modelos para que Base los conozca)
from server.routers import auth, projects, tasks

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="TaskHUD API",
    description="Sistema de gestion de tareas colaborativo",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.get("/healthz", tags=["health"])
def healthz():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
# Las rutas de tasks ya incluyen /projects/{id}/tasks y /tasks/{id}
app.include_router(tasks.router, prefix="/api", tags=["tasks"])

# El frontend se monta AL FINAL: si fuera antes, taparia las rutas de arriba.
# html=True hace que "/" sirva index.html.
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
