# CMB Audiovisuales

Aplicación con frontend Vite, API Flask y persistencia de programaciones en
MySQL. La lectura y la edición de las programaciones son abiertas y no requieren
inicio de sesión. Las escrituras están limitadas a 30 por minuto y dirección IP;
las lecturas, a 120 por minuto.

## Estructura

- `frontend/`: interfaz HTML, CSS y JavaScript existente, compilada con Vite.
- `backend/`: API Flask y conexión MySQL.
- `database/schema.sql`: esquema de servicios, asignaciones, tareas e historial.
- `tests/`: pruebas del frontend y de validación del backend.

## Frontend

Requiere Node.js y npm:

```powershell
cd frontend
npm install
npm run dev
npm test
npm run build
```

En desarrollo, Vite reenvía `/api` al backend. Configura `VITE_API_URL` solo
cuando el frontend deba conectarse a una API en otra dirección.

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
# Completa DB_USER y DB_PASSWORD, además de la configuración de DB_*.
python app.py
```

`DB_USER` y `DB_PASSWORD` son obligatorios. Para TLS configura `DB_SSL=1` y
`DB_SSL_CA` con el certificado de la autoridad certificadora; sin el CA la
conexión falla en lugar de desactivar la verificación. El cuerpo máximo de una
petición es 64 KB. La API valida los
puestos permitidos, hasta 12 asignaciones, 50 tareas y 2000 caracteres de
avisos.

`GET http://localhost:5000/api/health` responde `{"ok": true}`. Consulta el
historial con `GET /api/historial?fecha=AAAA-MM-DD&reunion=first`; devuelve las
20 entradas más recientes de esa reunión. Cada modificación guarda un snapshot
anterior; el endpoint
`POST /api/historial/deshacer?fecha=AAAA-MM-DD&reunion=first` restaura el último.
El límite de escrituras usa `memory://` por defecto; configura
`RATELIMIT_STORAGE_URI` con un almacén compartido si ejecutas varios procesos o
instancias.

La lista del frontend consume
`GET /api/servicios?desde=AAAA-MM-DD&hasta=AAAA-MM-DD`, que incluye conteos de
asignaciones y tareas y limita el rango a 366 días. Si no se indican fechas,
consulta desde 60 días antes hasta 60 días después de hoy. En la interfaz se
pueden cargar programaciones guardadas, editar tareas y responsables, vaciar
solo asignaciones y tareas conservando los datos del servicio, o eliminar el
servicio completo. Después de una eliminación, la interfaz permite deshacerla
durante 10 segundos mediante el snapshot del historial.

## Render

`render.yaml` prepara un servicio web Flask. Render instala las dependencias de
`backend/requirements.txt` y ejecuta:

```text
gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT
```

Configura `DB_*` en el entorno privado del servicio desplegado. Como la API no
requiere autenticación y permite escrituras, publícala solo en un entorno donde
el acceso abierto sea intencional.
