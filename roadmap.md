# Roadmap — CMB Audiovisuales

Documento de planeación. Las ideas vienen del ministerio y se implementan por fases, sin romper lo que ya está en producción.

Última actualización: 17 de diciembre de 2026

---

## 1. Qué tenemos hoy

App web del Ministerio de Audiovisuales (Centro Misionero Bethesda, Sede Centro), en producción.

- **Frontend:** HTML + JS + CSS con Vite, alojado como Static Site en Render.
- **Backend:** Python + Flask + PyMySQL + Flask-Limiter, servido con gunicorn (Render, plan gratis).
- **Base de datos:** TiDB Cloud Starter (compatible con MySQL). En local, MySQL 8.
- **Acceso:** abierto por enlace, sin login. El enlace circula solo dentro del ministerio.
- **Tablas:** `servicios`, `asignaciones`, `tareas`, `historial`.
- **Reuniones:** `first`, `second`, `fasting`, `worship`, `vigil`.
- **Puestos:** `stage`, `lyrics`, `camera1`, `camera2`, `photo`, `mainCamera`, cada uno con segmentos alabanza y prédica.
- **Funciones:** guardar, editar, listar y eliminar programaciones; vaciar asignaciones; tareas; historial con deshacer; control de conflictos por segmento; límites de peticiones por IP.
- **Personas:** lista fija en `main.js` (`PREDEFINED_PEOPLE`).

El mapa SVG de Audiovisuales no se modifica sin pedirlo.

---

## 2. Qué queremos lograr

Una sola app para tres ministerios (Audiovisuales, Alabanza y Jóvenes), que comparten casi las mismas personas.

```
Inicio (aseo del domingo + accesos)
├── Audiovisuales  → lo que ya existe
├── Alabanza       → mapa y puestos nuevos
├── Jóvenes        → obleas, prédica, ofrendas (opcional)
├── Canciones      → compartida entre Alabanza y Audiovisuales
└── Ayudas         → playlists y manual para gente nueva
```

---

## 3. Decisiones tomadas

- Una sola app, un repo y una base de datos. No se crean apps separadas.
- Las páginas nuevas se agregan sin reescribir la app actual de Audiovisuales.
- Las canciones van **dentro de la programación** (por fecha y reunión). Alabanza las llena; Audiovisuales las ve.
- Una sola lista de canciones, con marca opcional de alabanza o adoración. Tono y autor son opcionales.
- Al eliminar una programación se pregunta: solo puestos, o todo (puestos, canciones y tareas).
- El deshacer debe incluir las canciones.
- Catálogo de canciones en base de datos, no escrito en el código. Se importa una vez desde Holyrics (título y autor).
- Alabanza pega su mensaje de WhatsApp y la app lo interpreta, con vista previa para corregir.
- El manual de Ayudas vive en Google Docs, compartido como solo lector.
- Recordatorios: primero el botón gratis que abre WhatsApp con el mensaje escrito. El envío automático queda para el final.
- Acceso, teléfonos y protección: se dejan para el final.
- Diseño: boceto a mano primero, para que no se vea genérico.
- Mapa de Alabanza: se usa el que ya existe por ahora y se amplía al llegar a esa fase.

---

## 4. Pendientes por definir

- Mensajes de WhatsApp de vigilia y ayuno, para ver cómo escriben las listas.
- Nombres exactos de los puestos de Jóvenes (obleas, prédica, ofrendas).
- Si debe avisarse cuando una persona quede en dos ministerios en la misma reunión.
- Puestos finales de Alabanza y cuáles del coro son opcionales.
- Qué ministerios sirve cada persona.
- Cómo se hará el aseo (dos personas por domingo) y quién lo llena.

---

## 5. Reglas de trabajo

- Una rama por fase. Nada directo a `main`.
- Antes de cualquier migración: respaldo con MySQL Workbench (Data Export).
- Migraciones como script (`CREATE` o `ALTER`), nunca `DROP DATABASE`.
- Probar la migración en una copia local antes de producción.
- Mantener el esquema compatible con TiDB.
- Los tests usan base simulada: todo cambio de SQL se prueba además contra MySQL o TiDB real.
- Antes de cada commit: `git status`, confirmar que no entra ningún `.env`, y que `.env.example` solo tenga valores de ejemplo.
- Tras cada despliegue, revisar que Audiovisuales siga funcionando igual.

---

## 6. Fases

### Fase 0: Preparación (una sola vez)

- [ ] Confirmar que `main` está limpio y actualizado (`git status`, `git pull`)
- [ ] Crear la rama `feature/canciones`
- [ ] Respaldo de la base de producción con Workbench
- [ ] Base local con una copia de los datos de producción
- [ ] Guardar este archivo en el repo

### Fase 1: Canciones

- [ ] Migración: catálogo de canciones (nombre, autor)
- [ ] Migración: canciones por programación (orden, tipo, tono, popurrí, final)
- [ ] Probar la migración en local y luego en TiDB
- [ ] Backend: endpoints de catálogo, lista y búsqueda, con tests
- [ ] Incluir canciones en historial y deshacer
- [ ] Eliminar con dos opciones: solo puestos, o todo
- [ ] Frontend: pantalla de canciones con buscador y agregar canción nueva
- [ ] Pegar mensaje de WhatsApp con vista previa
- [ ] Script para importar desde Holyrics (título y autor)
- [ ] Probar con reuniones reales y hacer merge a `main`

### Fase 2: Base visual

- [ ] Colores y tipografía como variables CSS
- [ ] Arreglar el responsive en celular
- [ ] Boceto a mano del Inicio

### Fase 3: Inicio, aseo y Ayudas

- [ ] Audiovisuales pasa a su propia página, y el enlace actual sigue funcionando
- [ ] Página de inicio con accesos
- [ ] Aseo del domingo (dos personas por fecha)
- [ ] Ayudas: playlists de Spotify y YouTube, y manual en Google Docs

### Fase 4: Alabanza

- [ ] Lista de personas con sus ministerios
- [ ] Mapa con los puestos: batería, guitarra 1 y 2, bajo, piano 1 y 2, coro opcional
- [ ] Conectar las canciones con la programación de Alabanza
- [ ] Ampliar el mapa

### Fase 5: Jóvenes

- [ ] Puestos: obleas (2 personas), prédica, ofrendas (opcional)

### Fase 6: Remodelación y modo oscuro

- [ ] Rediseño según los bocetos
- [ ] Modo oscuro

### Fase 7: Recordatorios, teléfonos y acceso

- [ ] Botón "Enviar por WhatsApp" con mensaje escrito
- [ ] Definir protección de acceso antes de guardar teléfonos
- [ ] Evaluar envío automático (WhatsApp con costo por mensaje, o correo por API, ya que el plan gratis de Render bloquea SMTP)

---

## 7. Ideas aparte (sin fecha)

- Mapa interactivo con ficha del puesto y foto desde esa posición, en HTML/CSS/SVG, sin 3D.
- Aplicar esa idea también al mapa de Audiovisuales.