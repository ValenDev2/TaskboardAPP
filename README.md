# TaskHUD

Tablero Kanban colaborativo para gestionar tareas en equipo, inspirado en GitHub Issues.
Un creador arma un proyecto, carga tareas e invita a otras personas con un código; cada rol
tiene permisos distintos sobre las tareas.

**Demo:** https://taskhud.onrender.com
(el plan gratuito de Render duerme el servicio sin uso: la primera carga puede tardar cerca de un minuto)

## Qué hace

- Registro e inicio de sesión con JWT y contraseñas hasheadas con bcrypt.
- Proyectos con invitación por código de un solo uso.
- Tablero con cuatro columnas (Backlog, En curso, En revisión, Hecho) y arrastrar y soltar.
- Tareas con responsable y fecha límite (las vencidas se marcan), edición desde el detalle y
  un panel de equipo. Un miembro puede "tomar" una tarea sin responsable.
- Comentarios en cada tarea y ajustes del proyecto (renombrar o borrar, con confirmación).
- Feed de **actividad** del proyecto y **campanita** de avisos dentro de la app: te avisan
  cuando te asignan una tarea, alguien comenta o mueve una tarea tuya (asignada a vos o creada
  por vos), te sacan de un proyecto, o alguien se une a uno tuyo. Nunca te avisa de lo que
  hiciste vos. Tocar un aviso abre la tarea.
- Seguridad: límite de intentos de login y de registro, cabeceras de seguridad (CSP, HSTS,
  anti-clickjacking), clave secreta obligatoria en producción y login que no revela qué
  cuentas existen. Detalle en [docs/SEGURIDAD.md](docs/SEGURIDAD.md).
- Permisos por rol, validados en el servidor:

| Acción | Owner | Member |
| --- | :---: | :---: |
| Ver las tareas del proyecto | sí | sí |
| Crear y eliminar tareas | sí | no |
| Invitar personas | sí | no |
| Mover a cualquier columna | sí | no |
| Mover a *En curso* o *En revisión* | sí | sí |
| Pasar a *Hecho* | sí | no |
| Editar tareas y fecha límite | sí | no |
| Asignar tareas a otra persona | sí | no |
| Tomar una tarea sin responsable (o soltar la propia) | sí | sí |
| Comentar tareas | sí | sí |
| Borrar comentarios | todos | solo los propios |
| Ver el equipo | sí | sí |
| Editar o borrar el proyecto | sí | no |
| Quitar miembros del proyecto | sí | no |
| Tocar una tarea que ya está en *Hecho* | sí | no |

El flujo buscado: el member toma una tarea y la manda a revisión; el owner decide cuándo está hecha.

## Stack

- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic.
- **Base de datos:** PostgreSQL (SQLite para desarrollo local) con migraciones de Alembic.
- **Frontend:** HTML, CSS y JavaScript sin frameworks, servido por la misma aplicación.
- **Calidad:** pytest, ruff, Cypress (E2E) y GitHub Actions.
- **Infraestructura:** Docker y Docker Compose; desplegado en Render.

Una sola aplicación sirve la API bajo `/api` (documentación interactiva en `/api/docs`) y el
frontend en `/`. No hay CORS que configurar porque comparten origen.

## Correrlo en local

Con Python 3.12 o superior:

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
uvicorn server.main:app --reload
```

Abrir http://localhost:8000. Sin configurar nada usa SQLite (`taskboard.db`).

## Correrlo con Docker

Levanta la aplicación y PostgreSQL:

```bash
docker compose up --build
```

Abrir http://localhost:8000. Los datos de Postgres quedan en un volumen, así que sobreviven
a `docker compose down`.

## Kubernetes

Manifiestos Kustomize en `k8s/`, probados en CI con un clúster kind. Ver [docs/KUBERNETES.md](docs/KUBERNETES.md).


## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

La suite cubre autenticación y todas las reglas de permisos de la tabla de arriba. Para
correrla contra PostgreSQL en lugar de SQLite:

```bash
TEST_DATABASE_URL=postgresql://usuario:clave@localhost:5432/base_de_prueba pytest
```

En cada push, GitHub Actions corre el linter y los tests, y comprueba que la imagen de Docker
se construye.

## Tests end-to-end (Cypress)

Prueban la app completa en un navegador real: registro y login (con usuario o email), crear
proyectos y tareas, arrastrar tarjetas, invitaciones y las reglas de permisos de cada rol.
Necesitan Node.js 20 o superior y la app corriendo en `http://localhost:8000`.

```bash
cd e2e
npm install
npm run cy:open     # modo interactivo
npm run cy:run      # modo consola, como en el CI
```

Cada test crea sus propios usuarios, así que también se pueden correr contra el demo
(`npm run cy:run:prod`). En GitHub Actions corren en el job `e2e`.

## Configuración

Variables de entorno:

| Variable | Descripción | Por defecto |
| --- | --- | --- |
| `DATABASE_URL` | Conexión a la base. Acepta `sqlite://...`, `postgres://...` y `postgresql://...` | `sqlite:///./taskboard.db` |
| `SECRET_KEY` | Clave para firmar los JWT. Con una base que no sea SQLite es **obligatoria**: la app no arranca si es la de desarrollo o tiene menos de 32 caracteres | valor de desarrollo (solo SQLite) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Duración de la sesión | `10080` (7 días) |
| `CLIENT_IP_HEADER` | Cabecera con la IP real del cliente, para el límite de intentos. **En Render: `True-Client-IP`** | vacía |

Generar una clave: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

## Desplegar en Render

Servicio web con estos valores:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn server.main:app --host 0.0.0.0 --port $PORT`
- **Variables:** `DATABASE_URL` (la *Internal Database URL* de una base PostgreSQL de Render),
  `SECRET_KEY`, `CLIENT_IP_HEADER=True-Client-IP` y `PYTHON_VERSION` (por ejemplo `3.12.8`).

También se puede desplegar con el `Dockerfile` del repositorio.

## Estructura

```
server/
  main.py        aplicación, rutas y frontend
  auth.py        hash de contraseñas y JWT
  database.py    conexión (SQLite o PostgreSQL)
  models/        tablas
  db_migrate.py  aplica las migraciones al arrancar
  schemas/       validación de entrada y salida
  routers/       endpoints: auth, projects, tasks
migrations/      migraciones de Alembic
web/             frontend (HTML, CSS, JS)
docs/            documentación (base de datos)
tests/           pytest (API)
e2e/             Cypress (navegador)
```

## Base de datos

Diagrama de tablas y reglas de integridad en [docs/BASE_DE_DATOS.md](docs/BASE_DE_DATOS.md).
Medidas de seguridad y sus límites en [docs/SEGURIDAD.md](docs/SEGURIDAD.md).

## Próximos pasos

- Feed de actividad y notificaciones dentro de la app.
- Recuperar contraseña y verificar el email.
- Despliegue en Kubernetes con CD.
