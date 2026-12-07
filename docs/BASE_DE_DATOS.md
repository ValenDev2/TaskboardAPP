# Base de datos de TaskHUD

TaskHUD guarda todo en una base relacional: PostgreSQL en producción (Render, Docker) y
SQLite en desarrollo local. El código es el mismo para ambas; cambia solo la variable
`DATABASE_URL`.

## Tablas y relaciones

```mermaid
erDiagram
    users ||--o{ projects : "es owner de"
    users ||--o{ project_members : "participa"
    projects ||--o{ project_members : "tiene"
    projects ||--o{ tasks : "contiene"
    projects ||--o{ invitations : "genera"
    users ||--o{ tasks : "crea"
    users ||--o{ tasks : "es responsable de"
    tasks ||--o{ comments : "tiene"
    users ||--o{ comments : "escribe"
    projects ||--o{ activities : "registra"
    projects ||--o{ notifications : "genera"
    users ||--o{ notifications : "recibe"

    users {
        int id PK
        string username UK
        string email UK
        string password_hash
        datetime created_at
    }
    projects {
        int id PK
        string name
        string description
        int owner_id FK
        datetime created_at
    }
    project_members {
        int id PK
        int project_id FK
        int user_id FK
        string role "owner o member"
        datetime joined_at
    }
    tasks {
        int id PK
        int project_id FK
        int created_by FK
        string title
        string description
        string status "backlog, in_progress, in_review, done"
        int assignee_id FK "responsable, puede ser nulo"
        date due_date "fecha limite, puede ser nula"
        datetime created_at
        datetime updated_at
    }
    comments {
        int id PK
        int task_id FK
        int user_id FK
        string body
        datetime created_at
    }
    activities {
        int id PK
        int project_id FK
        int actor_id FK "quien lo hizo"
        string type "task_created, task_moved, comment..."
        int task_id "sin FK: la tarea puede borrarse"
        string text "ya armado: 'Ana movio X a En curso'"
        datetime created_at
    }
    notifications {
        int id PK
        int user_id FK "quien recibe el aviso"
        int project_id FK
        int task_id "sin FK, para abrir la tarea"
        string type
        string text
        bool read
        datetime created_at
    }
    invitations {
        int id PK
        int project_id FK
        string code UK
        string status "pending o accepted"
        datetime created_at
    }
```

- **users:** una fila por cuenta. La contraseña nunca se guarda: solo su hash bcrypt.
- **projects:** un tablero. `owner_id` apunta a quien lo creó.
- **project_members:** tabla intermedia que resuelve la relación muchos a muchos entre
  usuarios y proyectos (un usuario está en varios proyectos y un proyecto tiene varios
  usuarios). Acá vive el **rol** (`owner` o `member`), que es lo que decide los permisos.
- **tasks:** las tarjetas del tablero. La columna `status` es la columna Kanban donde está.
  `assignee_id` es el responsable (nulo = sin asignar) y `due_date` la fecha límite. Hay dos
  claves foráneas hacia `users` (quién la creó y quién es responsable).
- **comments:** conversación de cada tarea. Los puede escribir cualquier miembro; los borra su
  autor o el creador del proyecto.
- **activities:** el feed del proyecto. Cada evento (tarea creada, movida, asignada, eliminada,
  comentario, alguien se une o es quitado) deja una fila con el texto ya armado, así sigue
  leyéndose bien aunque después se borre la tarea. `task_id` no es clave foránea a propósito.
- **notifications:** los avisos de la campanita, una fila por persona avisada, con `read`.
  `server/services/activity.py` (`record()`) escribe el evento y sus avisos juntos, dentro de
  la misma transacción del cambio: o se guarda todo o nada.
- **invitations:** códigos de un solo uso. Al crearla queda `pending`; cuando alguien la usa
  para unirse pasa a `accepted` y deja de servir.

## Cómo se usa desde el código

1. **Modelos** (`server/models/`): cada clase Python es una tabla (SQLAlchemy ORM). En vez de
   escribir `SELECT * FROM users WHERE ...`, se escribe `db.query(User).filter(...)`.
2. **Sesiones** (`server/database.py`): cada request abre una sesión con `get_db()` y la
   cierra al terminar, incluso si hay un error.
3. **Schemas** (`server/schemas/`): Pydantic valida lo que entra y define lo que sale.
   Por ejemplo, nunca se devuelve `password_hash`.
4. **Migraciones:** el esquema lo maneja Alembic (carpeta `migrations/`). Al arrancar, la app
   corre `alembic upgrade head` y deja la base al día. Cada cambio de tablas es un archivo
   versionado, así se puede modificar una base con datos sin borrarla.

## Reglas de integridad

- `users.email`, `users.username` e `invitations.code` son únicos.
- Email y username se comparan **sin distinguir mayúsculas**: `Valen@Mail.com` y
  `valen@mail.com` son la misma cuenta. El email se guarda en minúsculas.
- Los usernames solo admiten letras, números, `_`, `.` y `-` (sin `@`), así el login puede
  distinguir un email de un usuario.
- **Borrado en cascada:** al borrar una tarea se borran sus comentarios, y al borrar un proyecto
  se borran sus tareas, comentarios, miembros, invitaciones, actividad y avisos. Lo resuelve el modelo (SQLAlchemy),
  en el orden correcto para que PostgreSQL no rechace el borrado.
- Las claves foráneas impiden, por ejemplo, crear una tarea en un proyecto inexistente.
- Los permisos (quién crea, mueve o borra tareas) se validan en el servidor, no en el
  frontend.

## Migraciones: cómo cambiar el esquema

1. Editar el modelo en `server/models/` (por ejemplo, agregar una columna).
2. Generar la migración comparando los modelos con la base:
   ```bash
   alembic revision --autogenerate -m "agregar fecha limite a tasks"
   ```
3. Revisar el archivo nuevo en `migrations/versions/`: autogenerate no detecta todo
   (renombres, por ejemplo) y hay que leerlo siempre.
4. Aplicarla: `alembic upgrade head` (o simplemente reiniciar la app).
5. Subir modelo y migración **en el mismo commit**.

El test `tests/test_migrations.py` falla si un modelo cambia sin su migración, así que el CI
avisa si se olvida el paso 2. Para volver atrás un paso: `alembic downgrade -1`.

Una base creada antes de usar Alembic (con `create_all`) se adopta sola: la app la marca como
`0001` al arrancar, sin tocar los datos.

Limitación conocida: la app aplica las migraciones al arrancar, lo cual es correcto con una
sola instancia. Con varias réplicas (Kubernetes) conviene correrlas en un Job aparte antes del
despliegue.
