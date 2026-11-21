# CMB Audiovisuales

Proyecto en transición hacia una aplicación con frontend Vite, backend Flask y
una futura base de datos MySQL. No se conecta a una base de datos ni comparte
programaciones todavía.

## Estructura

- `frontend/`: interfaz HTML, CSS y JavaScript existente, compilada con Vite.
- `backend/`: aplicación Flask y espacio para la futura conexión MySQL.
- `database/schema.sql`: reservado para el esquema, pendiente de aprobación.
- `tests/`: pruebas reutilizables de conflictos de asignación y orientación.
- `docs/`: espacio reservado para la documentación de la nueva arquitectura.

El plano SVG y los recursos visuales se conservan dentro de `frontend/`. La
interfaz funciona de manera independiente y guarda borradores únicamente en el
navegador actual; todavía no hay sincronización entre dispositivos.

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

La salida queda en `frontend/dist/`. Las pruebas reutilizables se ejecutan con:

```powershell
npm test
```

## Backend

Requiere Python:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

La ruta `GET /api/health` estará disponible en `http://127.0.0.1:5000/api/health`.
El módulo `database.py` es solo un placeholder: no abre conexiones ni contiene
credenciales.

## Render

`render.yaml` prepara un servicio web Flask. Render instalará las dependencias
de `backend/requirements.txt` y ejecutará:

```text
gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT
```

No se ha desplegado el servicio ni configurado una base MySQL. Las variables
futuras se enumeran sin valores secretos en `backend/.env.example`; se deben
configurar de forma privada antes de implementar sesiones o acceso a datos.

## Pendiente

No hay CRUD, conexión MySQL, migración de datos, autenticación, publicación
compartida ni protección de administración en esta etapa. El esquema definitivo
y las reglas de validación se definirán y revisarán antes de implementarlos.
