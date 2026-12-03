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
        datetime created_at
        datetime updated_at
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
- **invitations:** códigos de un solo uso. Al crearla queda `pending`; cuando alguien la usa
  para unirse pasa a `accepted` y deja de servir.

## Cómo se usa desde el código

1. **Modelos** (`server/models/`): cada clase Python es una tabla (SQLAlchemy ORM). En vez de
   escribir `SELECT * FROM users WHERE ...`, se escribe `db.query(User).filter(...)`.
2. **Sesiones** (`server/database.py`): cada request abre una sesión con `get_db()` y la
   cierra al terminar, incluso si hay un error.
3. **Schemas** (`server/schemas/`): Pydantic valida lo que entra y define lo que sale.
   Por ejemplo, nunca se devuelve `password_hash`.
4. **Creación de tablas:** al arrancar, `Base.metadata.create_all()` crea las tablas que no
   existan. No modifica tablas ya creadas.

## Reglas de integridad

- `users.email`, `users.username` e `invitations.code` son únicos.
- Email y username se comparan **sin distinguir mayúsculas**: `Valen@Mail.com` y
  `valen@mail.com` son la misma cuenta. El email se guarda en minúsculas.
- Los usernames solo admiten letras, números, `_`, `.` y `-` (sin `@`), así el login puede
  distinguir un email de un usuario.
- Las claves foráneas impiden, por ejemplo, crear una tarea en un proyecto inexistente.
- Los permisos (quién crea, mueve o borra tareas) se validan en el servidor, no en el
  frontend.

## Limitación conocida

`create_all` no migra tablas existentes: si se agrega una columna a un modelo, la base ya
creada no la tiene. La solución profesional son migraciones con **Alembic**, que es un paso
pendiente del roadmap.
