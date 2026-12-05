import json
import os
import re
from datetime import date, time, timedelta

import pymysql
from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from database import (
    DatabaseConfigurationError,
    audit,
    close_db,
    get_db,
    q,
    run,
)


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
app.teardown_appcontext(close_db)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["300 per minute"],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)

MEETINGS = {"first", "second", "fasting", "worship", "vigil"}
SEGMENTS = {"alabanza", "predica"}
SHARED_POSTS = {"stage", "lyrics"}
POSTS = {"stage", "lyrics", "camera1", "camera2", "photo", "mainCamera"}
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")


def valid_service_key(fecha, reunion):
    if (
        not isinstance(fecha, str)
        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha)
        or not isinstance(reunion, str)
    ):
        return False
    try:
        date.fromisoformat(fecha)
    except ValueError:
        return False
    return reunion in MEETINGS


def service_date_range(desde, hasta):
    today = date.today()
    start = (today - timedelta(days=60)).isoformat() if desde is None else desde
    end = (today + timedelta(days=60)).isoformat() if hasta is None else hasta
    try:
        if not isinstance(start, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start):
            return None
        if not isinstance(end, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", end):
            return None
        start = date.fromisoformat(start)
        end = date.fromisoformat(end)
    except ValueError:
        return None
    if start > end or (end - start).days > 366:
        return None
    return start, end


def hhmm(t):
    if t is None:
        return None
    seconds = int(t.total_seconds())
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}"


def snapshot_time(value):
    if value is None:
        return None
    if hasattr(value, "total_seconds"):
        seconds = int(value.total_seconds())
    else:
        seconds = value.hour * 3600 + value.minute * 60 + value.second
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"


def service_snapshot(fecha, reunion):
    servicio = q(
        "SELECT id, hora_llegada, vestimenta, avisos "
        "FROM servicios WHERE fecha=%s AND reunion=%s FOR UPDATE",
        (fecha, reunion),
        one=True,
    )
    if servicio is None:
        return {
            "existe": False,
            "fecha": fecha,
            "reunion": reunion,
            "hora_llegada": None,
            "vestimenta": None,
            "avisos": None,
            "asignaciones": [],
            "tareas": [],
        }, None

    asignaciones = q(
        "SELECT puesto, segmento, persona FROM asignaciones "
        "WHERE servicio_id=%s ORDER BY id",
        (servicio["id"],),
    )
    tareas = q(
        "SELECT texto, responsable, hecha FROM tareas "
        "WHERE servicio_id=%s ORDER BY id",
        (servicio["id"],),
    )
    return {
        "existe": True,
        "fecha": fecha,
        "reunion": reunion,
        "hora_llegada": snapshot_time(servicio["hora_llegada"]),
        "vestimenta": servicio["vestimenta"],
        "avisos": servicio["avisos"],
        "asignaciones": asignaciones,
        "tareas": [
            {**task, "hecha": bool(task["hecha"])}
            for task in tareas
        ],
    }, servicio["id"]


def validate_service_payload(data):
    if not isinstance(data, dict):
        return "El cuerpo debe ser un objeto JSON."
    if not valid_service_key(data.get("fecha"), data.get("reunion")):
        return "La fecha o reunión no es válida."
    time_value = data.get("hora_llegada")
    if time_value is not None:
        if not isinstance(time_value, str) or not TIME_PATTERN.fullmatch(time_value):
            return "La hora de llegada debe tener formato HH:MM."
        try:
            time.fromisoformat(time_value)
        except ValueError:
            return "La hora de llegada no es válida."
    if data.get("vestimenta") is not None and (
        not isinstance(data["vestimenta"], str) or len(data["vestimenta"]) > 40
    ):
        return "La vestimenta debe ser texto de hasta 40 caracteres."
    if data.get("avisos") is not None and (
        not isinstance(data["avisos"], str) or len(data["avisos"]) > 2000
    ):
        return "Los avisos deben ser texto de hasta 2000 caracteres."

    assignments = data.get("asignaciones", [])
    tasks = data.get("tareas", [])
    if not isinstance(assignments, list) or not isinstance(tasks, list):
        return "Asignaciones y tareas deben ser listas."
    if len(assignments) > 12:
        return "No se permiten más de 12 asignaciones."
    if len(tasks) > 50:
        return "No se permiten más de 50 tareas."
    seen = set()
    for item in assignments:
        if not isinstance(item, dict):
            return "Cada asignación debe ser un objeto."
        role = item.get("puesto")
        segment = item.get("segmento")
        person = item.get("persona")
        if (
            not isinstance(role, str) or role not in POSTS
            or not isinstance(segment, str) or segment not in SEGMENTS
            or not isinstance(person, str) or not person.strip() or len(person) > 100
        ):
            return "Una asignación contiene datos no válidos."
        key = (role, segment)
        if key in seen:
            return "No se permiten asignaciones duplicadas."
        seen.add(key)
    por_segmento = {}
    for item in assignments:
        persona = item["persona"].strip().casefold()
        por_segmento.setdefault((item["segmento"], persona), set()).add(item["puesto"])
    for (segmento, _persona), puestos in por_segmento.items():
        if len(puestos) > 1 and not puestos <= SHARED_POSTS:
            return f"En {segmento} una persona solo puede tener un puesto (salvo escena y pantallas)."
    for item in tasks:
        if not isinstance(item, dict):
            return "Cada tarea debe ser un objeto."
        text = item.get("texto")
        responsable = item.get("responsable")
        hecha = item.get("hecha", False)
        if (
            not isinstance(text, str) or not text.strip() or len(text) > 255
            or (responsable is not None and (not isinstance(responsable, str) or len(responsable) > 100))
            or not isinstance(hecha, bool)
        ):
            return "Una tarea contiene datos no válidos."
    return None


@app.errorhandler(pymysql.MySQLError)
def handle_database_error(error):
    db = g.get("db")
    if db is not None:
        db.rollback()
    app.logger.error("Error al consultar la base de datos: %s", error)
    return jsonify({"error": "Error al acceder a la base de datos."}), 500


@app.errorhandler(DatabaseConfigurationError)
def handle_database_configuration_error(error):
    app.logger.error("Configuración de base de datos incompleta: %s", error)
    return jsonify({"error": str(error)}), 500


@app.errorhandler(413)
def handle_request_too_large(_error):
    return jsonify({"error": "El cuerpo de la solicitud supera el límite de 64 KB."}), 413


@app.errorhandler(429)
def handle_rate_limit(_error):
    return jsonify({"error": "Se alcanzó el límite de solicitudes. Inténtalo de nuevo más tarde."}), 429


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    origin = request.headers.get("Origin")
    allowed_origins = {
        value.strip().rstrip("/")
        for value in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
        if value.strip()
    }
    if origin and origin.rstrip("/") in allowed_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers.add("Vary", "Origin")
    return response


@app.get("/api/health")
@limiter.limit("300 per minute")
def health():
    return jsonify({"ok": True})


@app.get("/api/servicio")
@limiter.limit("300 per minute")
def get_service():
    fecha = request.args.get("fecha")
    reunion = request.args.get("reunion")
    if not valid_service_key(fecha, reunion):
        return jsonify({"error": "Indica una fecha y reunión válidas."}), 400

    servicio = q(
        "SELECT id, fecha, reunion, hora_llegada, vestimenta, avisos "
        "FROM servicios WHERE fecha=%s AND reunion=%s",
        (fecha, reunion),
        one=True,
    )
    if servicio is None:
        return jsonify({"existe": False, "asignaciones": [], "tareas": []})

    asignaciones = q(
        "SELECT puesto, segmento, persona FROM asignaciones "
        "WHERE servicio_id=%s ORDER BY id",
        (servicio["id"],),
    )
    tareas = q(
        "SELECT texto, responsable, hecha FROM tareas "
        "WHERE servicio_id=%s ORDER BY id",
        (servicio["id"],),
    )
    return jsonify({
        "existe": True,
        "fecha": fecha,
        "reunion": reunion,
        "hora_llegada": hhmm(servicio["hora_llegada"]),
        "vestimenta": servicio["vestimenta"],
        "avisos": servicio["avisos"],
        "asignaciones": asignaciones,
        "tareas": [
            {**task, "hecha": bool(task["hecha"])}
            for task in tareas
        ],
    })


@app.get("/api/servicios")
@limiter.limit("300 per minute")
def list_services():
    date_range = service_date_range(
        request.args.get("desde"),
        request.args.get("hasta"),
    )
    if date_range is None:
        return jsonify({"error": "El rango de fechas no es válido (máximo 366 días)."}), 400
    desde, hasta = date_range
    services = q(
        "SELECT s.fecha, s.reunion, s.hora_llegada, s.vestimenta, "
        "COALESCE(a.asignaciones_count, 0) AS asignaciones_count, "
        "COALESCE(t.tareas_count, 0) AS tareas_count "
        "FROM servicios s "
        "LEFT JOIN (SELECT servicio_id, COUNT(*) AS asignaciones_count "
        "FROM asignaciones GROUP BY servicio_id) a ON a.servicio_id=s.id "
        "LEFT JOIN (SELECT servicio_id, COUNT(*) AS tareas_count "
        "FROM tareas GROUP BY servicio_id) t ON t.servicio_id=s.id "
        "WHERE s.fecha >= %s AND s.fecha <= %s "
        "ORDER BY s.fecha DESC, s.reunion ASC",
        (desde, hasta),
    )
    return jsonify({"servicios": [
        {
            "fecha": service["fecha"].isoformat(),
            "reunion": service["reunion"],
            "hora_llegada": hhmm(service["hora_llegada"]),
            "vestimenta": service["vestimenta"],
            "asignaciones_count": int(service["asignaciones_count"]),
            "tareas_count": int(service["tareas_count"]),
        }
        for service in services
    ]})


@app.put("/api/servicio")
@limiter.shared_limit("30 per minute", scope="service-write")
def put_service():
    data = request.get_json(silent=True)
    error = validate_service_payload(data)
    if error:
        return jsonify({"error": error}), 400

    db = get_db()
    snapshot, servicio_id = service_snapshot(data["fecha"], data["reunion"])
    if servicio_id is not None:
        audit(servicio_id, "guardar", snapshot)
    run(
        "INSERT INTO servicios (fecha, reunion, hora_llegada, vestimenta, avisos) "
        "VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
        "id=LAST_INSERT_ID(id), hora_llegada=VALUES(hora_llegada), "
        "vestimenta=VALUES(vestimenta), avisos=VALUES(avisos)",
        (data["fecha"], data["reunion"], data.get("hora_llegada"),
         data.get("vestimenta"), data.get("avisos")),
    )
    servicio_id = q("SELECT LAST_INSERT_ID() AS id", one=True)["id"]
    if not snapshot["existe"]:
        audit(servicio_id, "guardar", snapshot)
    run("DELETE FROM asignaciones WHERE servicio_id=%s", (servicio_id,))
    run("DELETE FROM tareas WHERE servicio_id=%s", (servicio_id,))

    for item in data.get("asignaciones", []):
        run(
            "INSERT INTO asignaciones (servicio_id, puesto, segmento, persona) "
            "VALUES (%s,%s,%s,%s)",
            (servicio_id, item["puesto"], item["segmento"], item["persona"].strip()),
        )
    for item in data.get("tareas", []):
        run(
            "INSERT INTO tareas (servicio_id, texto, responsable, hecha) VALUES (%s,%s,%s,%s)",
            (servicio_id, item["texto"].strip(), item.get("responsable") or None, item.get("hecha", False)),
        )
    db.commit()
    return jsonify({"ok": True})


@app.delete("/api/servicio")
@limiter.shared_limit("30 per minute", scope="service-write")
def delete_service():
    fecha = request.args.get("fecha")
    reunion = request.args.get("reunion")
    if not valid_service_key(fecha, reunion):
        return jsonify({"error": "Indica una fecha y reunión válidas."}), 400

    db = get_db()
    snapshot, servicio_id = service_snapshot(fecha, reunion)
    if servicio_id is not None:
        audit(servicio_id, "vaciar", snapshot)
        run("DELETE FROM servicios WHERE id=%s", (servicio_id,))
    db.commit()
    return jsonify({"ok": True})


@app.get("/api/historial")
@limiter.limit("300 per minute")
def get_history():
    fecha = request.args.get("fecha")
    reunion = request.args.get("reunion")
    if not valid_service_key(fecha, reunion):
        return jsonify({"error": "Indica una fecha y reunión válidas."}), 400

    servicio = q(
        "SELECT id FROM servicios WHERE fecha=%s AND reunion=%s",
        (fecha, reunion),
        one=True,
    )
    servicio_id = servicio["id"] if servicio else -1
    entries = q(
        "SELECT id, accion, detalle, creado_en FROM historial "
        "WHERE servicio_id=%s OR ("
        "JSON_UNQUOTE(JSON_EXTRACT(detalle, '$.fecha'))=%s AND "
        "JSON_UNQUOTE(JSON_EXTRACT(detalle, '$.reunion'))=%s) "
        "ORDER BY id DESC LIMIT 20",
        (servicio_id, fecha, reunion),
    )
    for entry in entries:
        if isinstance(entry["detalle"], str):
            entry["detalle"] = json.loads(entry["detalle"])
    return jsonify({"historial": entries})


def restore_snapshot(snapshot):
    if snapshot.get("existe"):
        hora = snapshot.get("hora_llegada")
        hora_validacion = hora
        if isinstance(hora, str) and re.fullmatch(r"\d{2}:\d{2}:\d{2}", hora):
            try:
                time.fromisoformat(hora)
            except ValueError as error:
                raise ValueError("El snapshot guardado no es válido.") from error
            hora_validacion = hora[:5]
        payload = {
            "fecha": snapshot["fecha"],
            "reunion": snapshot["reunion"],
            "hora_llegada": hora_validacion,
            "vestimenta": snapshot.get("vestimenta"),
            "avisos": snapshot.get("avisos"),
            "asignaciones": snapshot.get("asignaciones", []),
            "tareas": snapshot.get("tareas", []),
        }
        error = validate_service_payload(payload)
        if error:
            raise ValueError("El snapshot guardado no es válido.")
        run(
            "INSERT INTO servicios (fecha, reunion, hora_llegada, vestimenta, avisos) "
            "VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
            "id=LAST_INSERT_ID(id), hora_llegada=VALUES(hora_llegada), "
            "vestimenta=VALUES(vestimenta), avisos=VALUES(avisos)",
            (payload["fecha"], payload["reunion"], hora,
             payload["vestimenta"], payload["avisos"]),
        )
        servicio_id = q("SELECT LAST_INSERT_ID() AS id", one=True)["id"]
        run("DELETE FROM asignaciones WHERE servicio_id=%s", (servicio_id,))
        run("DELETE FROM tareas WHERE servicio_id=%s", (servicio_id,))
        for item in payload["asignaciones"]:
            run(
                "INSERT INTO asignaciones (servicio_id, puesto, segmento, persona) "
                "VALUES (%s,%s,%s,%s)",
                (servicio_id, item["puesto"], item["segmento"], item["persona"].strip()),
            )
        for item in payload["tareas"]:
            run(
                "INSERT INTO tareas (servicio_id, texto, responsable, hecha) "
                "VALUES (%s,%s,%s,%s)",
                (servicio_id, item["texto"].strip(), item.get("responsable") or None, item.get("hecha", False)),
            )
        return servicio_id

    servicio = q(
        "SELECT id FROM servicios WHERE fecha=%s AND reunion=%s",
        (snapshot["fecha"], snapshot["reunion"]),
        one=True,
    )
    if servicio:
        run("DELETE FROM servicios WHERE id=%s", (servicio["id"],))
    return servicio["id"] if servicio else None


@app.post("/api/historial/deshacer")
@limiter.shared_limit("30 per minute", scope="service-write")
def undo_latest_change():
    fecha = request.args.get("fecha")
    reunion = request.args.get("reunion")
    if not valid_service_key(fecha, reunion):
        return jsonify({"error": "Indica una fecha y reunión válidas."}), 400

    entry = q(
        "SELECT servicio_id, detalle FROM historial WHERE "
        "JSON_UNQUOTE(JSON_EXTRACT(detalle, '$.fecha'))=%s AND "
        "JSON_UNQUOTE(JSON_EXTRACT(detalle, '$.reunion'))=%s AND "
        "JSON_EXTRACT(detalle, '$.existe') IS NOT NULL "
        "ORDER BY id DESC LIMIT 1",
        (fecha, reunion),
        one=True,
    )
    if entry is None:
        return jsonify({"error": "No hay cambios que se puedan deshacer."}), 404

    snapshot = entry["detalle"]
    if isinstance(snapshot, str):
        snapshot = json.loads(snapshot)
    db = get_db()
    current_snapshot, current_service_id = service_snapshot(fecha, reunion)
    audit(current_service_id or entry["servicio_id"], "guardar", current_snapshot)
    try:
        restore_snapshot(snapshot)
    except ValueError as error:
        db.rollback()
        return jsonify({"error": str(error)}), 400
    db.commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
    )
