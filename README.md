# CMB Audiovisuales

Aplicación para organizar la programación audiovisual del ministerio: servicios,
personas, puestos y tareas. Incluye un mapa SVG de la sala y los segmentos
**alabanza** y **prédica**. El acceso es abierto por enlace, sin inicio de
sesión; está pensado para el grupo del ministerio, no para publicar información
privada.

## Estructura

- `frontend/`: interfaz web HTML, CSS y JavaScript, compilada con Vite.
- `backend/`: API Python con Flask y conexión MySQL/TiDB mediante PyMySQL.
- `database/`: esquema SQL.
- `tests/`: pruebas del frontend y backend.
- `docs/`: documentos y recursos de apoyo.
- `render.yaml`: Blueprint de Render para la API y el sitio estático.

## Base de datos

En producción usa **TiDB Cloud Starter**, compatible con el protocolo MySQL.
Mantén el límite de gasto del cluster en **0** para evitar cargos. En local se
puede usar **MySQL 8**.

Desde la raíz del repositorio, para MySQL 8 local con `mysql` en el `PATH`:

```powershell
cmd /c "mysql -u root -p < database\schema.sql"
```

En TiDB Cloud, abre el SQL Editor del cluster y ejecuta `database/schema.sql`.
El archivo actual usa `CREATE DATABASE IF NOT EXISTS` y `USE`; no contiene
`DROP DATABASE`. Si TiDB ya te proporciona una base de datos seleccionada y el
usuario no puede crear o cambiar bases, quita las sentencias `CREATE DATABASE`
y `USE`, selecciona esa base en el editor y ejecuta el resto del esquema. Si
usas una copia antigua que contenga `DROP DATABASE`, quita esa sentencia y no
la ejecutes en producción.

El certificado CA público está en `backend/isrgrootx1.pem`. La conexión a TiDB
debe usar `DB_SSL=1` y `DB_SSL_CA`; desde `backend/` usa
`DB_SSL_CA=isrgrootx1.pem`.

## Variables de entorno

`backend/database.py` requiere estas variables:

| Variable | Ejemplo | Uso |
| --- | --- | --- |
| `DB_HOST` | `gateway.example.tidbcloud.com` | Host del cluster; en MySQL local, `localhost`. |
| `DB_PORT` | `4000` | Puerto TiDB Cloud; normalmente `3306` en MySQL local. |
| `DB_USERNAME` | `usuario.ejemplo` | Usuario de la base de datos. |
| `DB_PASSWORD` | `reemplazar_por_un_secreto` | Contraseña; nunca la escribas en el código ni en Git. |
| `DB_DATABASE` | `cmb_audiovisuales` | Base seleccionada. |
| `DB_SSL` | `1` | `1` activa TLS; `0` lo desactiva (valor predeterminado). |
| `DB_SSL_CA` | `isrgrootx1.pem` | Ruta al CA; obligatorio cuando `DB_SSL=1`. |

`backend/app.py` también lee:

| Variable | Ejemplo | Uso |
| --- | --- | --- |
| `PORT` | `5000` | Puerto local predeterminado; Render proporciona su propio valor. |
| `RATELIMIT_STORAGE_URI` | `memory://` | Almacén del limitador; predeterminado `memory://`. |
| `CORS_ALLOWED_ORIGINS` | `https://mi-frontend.onrender.com` | Orígenes permitidos, separados por comas. |

El frontend reconoce `VITE_API_URL`; déjala vacía si usarás la regla Rewrite de
Render descrita abajo. Los ejemplos de este documento son ficticios. Usa
`backend/.env` local y variables privadas en Render. **Nunca subas
`backend/.env`**; `.gitignore` lo excluye.

## Ejecución local en PowerShell

Desde la raíz, inicia el backend:

```powershell
Set-Location .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edita .env con los datos de MySQL local o TiDB Cloud.
python app.py
```

En otra terminal, desde la raíz, inicia el frontend:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Vite reenvía `/api` al backend local en `http://localhost:5000`. Para probar la
conexión real a la base, consulta un servicio:

```powershell
Invoke-RestMethod "http://localhost:5000/api/servicio?fecha=2026-12-06&reunion=first"
```

La respuesta `{"ok":true}` de `http://localhost:5000/api/health` solo comprueba
que la API está activa; `/api/servicio` también comprueba la conexión a la base.

## Pruebas

Desde `frontend/`:

```powershell
npm test
```

Desde la raíz, usando el entorno virtual del backend:

```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s tests -p test_backend_validation.py
```

## Despliegue en Render

### API — Web Service

`render.yaml` define la API Flask con:

- Build: `pip install -r backend/requirements.txt`
- Start: `gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT`
- Health check: `/api/health`

Configura `DB_HOST`, `DB_USERNAME` y `DB_PASSWORD` con los datos del cluster;
el Blueprint fija `DB_PORT=4000`, `DB_DATABASE=cmb_audiovisuales` y `DB_SSL=1`.
Incluye el CA público `backend/isrgrootx1.pem` en el repositorio y configura
`DB_SSL_CA=isrgrootx1.pem` (el proceso Gunicorn cambia a `backend/`).

### Frontend — Static Site

El Blueprint usa la raíz `frontend/`, ejecuta `npm install && npm run build` y
publica `dist/`. En el Dashboard de Render añade la regla:

- Source: `/api/*`
- Action: **Rewrite**
- Destination: `https://<url-de-tu-api-en-render>/api/*`

Deja `VITE_API_URL` vacía para que el navegador use `/api` y Render reescriba
esas solicitudes hacia la API. Configura `CORS_ALLOWED_ORIGINS` con el origen
del frontend si conectas directamente con `VITE_API_URL` en vez de usar Rewrite.

Los servicios gratuitos de Render suspenden la API tras **15 minutos sin
tráfico**; la primera solicitud posterior puede tardar mientras vuelve a iniciar.

## Seguridad y operación

El enlace da acceso abierto, sin login, a las lecturas y escrituras. Compártelo
solo con el grupo del ministerio y no guardes datos privados. Flask-Limiter
permite 300 lecturas y 30 escrituras por minuto y por IP; detrás de Render se
usa la IP reenviada por el proxy.

Cada cambio conserva un snapshot en el historial y la interfaz permite deshacer
el último cambio; después de eliminar o vaciar una programación muestra una
opción de deshacer durante 10 segundos.

Haz un respaldo manual mensual con **MySQL Workbench → Data Export**. Exporta
la base `cmb_audiovisuales` a un archivo SQL y guarda la copia en un lugar
seguro, fuera del repositorio.
