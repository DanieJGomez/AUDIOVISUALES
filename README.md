# CMB Audiovisuales

Aplicación con frontend Vite, API Flask y persistencia de programaciones en
MySQL. El token de administración protege las operaciones de guardar y vaciar;
al configurarlo en el frontend queda visible para sus usuarios y no reemplaza
un sistema de inicio de sesión.

## Estructura

- `frontend/`: interfaz HTML, CSS y JavaScript existente, compilada con Vite.
- `backend/`: API Flask y conexión MySQL.
- `database/schema.sql`: esquema de servicios, asignaciones, tareas e historial.
- `tests/`: pruebas reutilizables de conflictos de asignación y orientación.

## Frontend

Requiere Node.js y npm:

```powershell
cd frontend
npm install
npm run dev
```

Para compilar, ejecutar desde `frontend/`:

```powershell
npm run build
```

Las pruebas frontend se ejecutan con `npm test`. Las reglas de asignaciones del
backend se pueden validar desde la raíz con:

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s tests -p test_backend_validation.py
```

## Backend

Requiere Python y MySQL 8. Desde la raíz del proyecto, crea el esquema:

```powershell
cmd /c "mysql -u root -p < database\schema.sql"
```

Después configura y ejecuta el backend:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Completa DB_* y ADMIN_TOKEN en backend/.env antes de iniciar.
python app.py
```

`GET http://localhost:5000/api/health` responde `{"ok": true}`. En desarrollo,
Vite reenvía `/api` al backend. Copia `frontend/.env.example` a
`frontend/.env` y configura `VITE_ADMIN_TOKEN` con el mismo valor de
`ADMIN_TOKEN`; ese token se incluye en el JavaScript del navegador, por lo que
debe tratarse como una protección provisional para un grupo de confianza.

## Render

`render.yaml` prepara un servicio web Flask. Render instalará las dependencias
de `backend/requirements.txt` y ejecutará:

```text
gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT
```

Configura `DB_*` y `ADMIN_TOKEN` en el entorno privado del servicio desplegado.
No uses `VITE_ADMIN_TOKEN` como secreto en un frontend público; implementa
autenticación de usuarios antes de exponer la administración fuera de un
entorno de confianza.
