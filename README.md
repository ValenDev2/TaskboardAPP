# TaskHUD 🚀

Sistema de gestión de tareas colaborativo para equipos — Aplicación de escritorio nativa multiplataforma con backend en la nube.

## 📌 Características

- **Cliente Desktop Nativo:** Desarrollado con Python (`pywebview` + `PyQt5`) para una experiencia ligera sin depender de un navegador tradicional.
- **Backend en la Nube:** API REST de alto rendimiento construida en **FastAPI**, desplegada en **Render** (`https://taskhud.onrender.com`).
- **Autenticación & Persistencia:** Seguridad con tokens JWT, encriptación bcrypt y ORM **SQLAlchemy**.
- **Ejecutables Portátiles:** Generación de paquetes independientes precompilados para **Windows (`TaskHUD.exe`)** y **Linux**.

---

## 🚀 Uso Rápido (Ejecutables Precompilados)

Si solo deseas ejecutar la aplicación sin configurar un entorno de desarrollo en Python:

### 🪟 Windows
1. Ve a la carpeta `dist/TaskHUD/`.
2. Haz doble clic en **`TaskHUD.exe`** para iniciar la aplicación.

### 🐧 Linux (CachyOS / Arch / Ubuntu / Debian)
1. Ejecuta el binario desde la terminal:
   ```bash
   ./dist/TaskHUD/TaskHUD

    (Opcional) Puedes instalar el lanzador en tu menú de aplicaciones creando el acceso directo en ~/.local/share/applications/taskhud.desktop.



## 🛠️ Entorno de Desarrollo Local

### Requisitos Previos
- Python 3.11 o superior
- `pip`

### 1. Clonar e Instalar Dependencias
```bash
git clone [https://github.com/ValenDev2/TaskboardAPP.git](https://github.com/ValenDev2/TaskboardAPP.git)
cd TaskboardAPP

# Crear entorno virtual
python -m venv venv

# Activar entorno virtual
# En Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# En Linux (Fish / Bash):
source venv/bin/activate.fish  # o source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

2. Ejecutar el Cliente Desktop
python client/main.py

3. (Opcional) Ejecutar Backend Localmente
uvicorn server.main:app --reload --port 8000

La documentación interactiva de Swagger UI estará disponible en http://localhost:8000/docs.

📦 Compilación con PyInstaller
Para reconstruir los ejecutables portátiles desatendidos desde el código fuente:

En Windows (PowerShell):
pyinstaller --noconfirm --windowed --onedir --add-data "client\ui;ui" --name "TaskHUD" client\main.py

En Linux (Terminal):
pyinstaller --noconfirm --windowed --onedir --add-data "client/ui:ui" --name "TaskHUD" client/main.py

📁 Estructura del Proyecto

TaskboardAPP/
├── server/              # API Backend (FastAPI + SQLAlchemy)
│   ├── models/          # Modelos de base de datos
│   ├── routers/         # Endpoints agrupados (/auth, /projects, /tasks)
│   ├── database.py      # Conexión ORM
│   └── main.py          # Entry point de FastAPI
├── client/              # Cliente Desktop (PyWebView + PyQt5)
│   ├── main.py          # Entry point e integración nativa
│   └── ui/              # Frontend (HTML5, CSS3, JavaScript ES6)
├── dist/                # Binarios ejecutables compilados (TaskHUD.exe / TaskHUD Linux)
├── requirements.txt     # Dependencias de Python
└── README.md            # Documentación del proyecto