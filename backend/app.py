import hmac
import os
import re
from datetime import date, time

import pymysql
from flask import Flask, g, jsonify, request

from database import audit, close_db, get_db, q, run


app = Flask(__name__)
app.teardown_appcontext(close_db)

MEETINGS = {"first", "second", "fasting", "worship", "vigil"}
SEGMENTS = {"alabanza", "predica"}
SHARED_POSTS = {"stage", "lyrics"}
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


def admin_authorized():
    token = os.getenv("ADMIN_TOKEN", "")
    supplied = request.headers.get("X-Admin-Token", "")
    return bool(token) and hmac.compare_digest(token, supplied)


def hhmm(t):
    if t is None:
        return None
    seconds = int(t.total_seconds())
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}"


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
    if data.get("avisos") is not None and not isinstance(data["avisos"], str):
        return "Los avisos deben ser texto."

    assignments = data.get("asignaciones", [])
    tasks = data.get("tareas", [])
    if not isinstance(assignments, list) or not isinstance(tasks, list):
        return "Asignaciones y tareas deben ser listas."
    seen = set()
    for item in assignments:
        if not isinstance(item, dict):
            return "Cada asignación debe ser un objeto."
        role = item.get("puesto")
        segment = item.get("segmento")
        person = item.get("persona")
        if (
            not isinstance(role, str) or not role or len(role) > 60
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


@app.get("/api/health")
def health():
    return jsonify({"ok": True})


@app.get("/api/servicio")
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


@app.put("/api/servicio")
def put_service():
    if not admin_authorized():
        return jsonify({"error": "Token de administración no válido."}), 401
    data = request.get_json(silent=True)
    error = validate_service_payload(data)
    if error:
        return jsonify({"error": error}), 400

    db = get_db()
    run(
        "INSERT INTO servicios (fecha, reunion, hora_llegada, vestimenta, avisos) "
        "VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
        "id=LAST_INSERT_ID(id), hora_llegada=VALUES(hora_llegada), "
        "vestimenta=VALUES(vestimenta), avisos=VALUES(avisos)",
        (data["fecha"], data["reunion"], data.get("hora_llegada"),
         data.get("vestimenta"), data.get("avisos")),
    )
    servicio_id = q("SELECT LAST_INSERT_ID() AS id", one=True)["id"]
    run("DELETE FROM asignaciones WHERE servicio_id=%s", (servicio_id,))
    run("DELETE FROM tareas WHERE servicio_id=%s", (servicio_id,))

    for item in data.get("asignaciones", []):
        run(
            "INSERT INTO asignaciones (servicio_id, puesto, segmento, persona) "
            "VALUES (%s,%s,%s,%s)",
            (servicio_id, item["puesto"], item.get("segmento", "todo"), item["persona"].strip()),
        )
    for item in data.get("tareas", []):
        run(
            "INSERT INTO tareas (servicio_id, texto, responsable, hecha) VALUES (%s,%s,%s,%s)",
            (servicio_id, item["texto"].strip(), item.get("responsable") or None, item.get("hecha", False)),
        )
    audit(servicio_id, "guardar", {
        "asignaciones": len(data.get("asignaciones", [])),
        "tareas": len(data.get("tareas", [])),
    })
    db.commit()
    return jsonify({"ok": True})


@app.delete("/api/servicio")
def delete_service():
    if not admin_authorized():
        return jsonify({"error": "Token de administración no válido."}), 401
    fecha = request.args.get("fecha")
    reunion = request.args.get("reunion")
    if not valid_service_key(fecha, reunion):
        return jsonify({"error": "Indica una fecha y reunión válidas."}), 400

    db = get_db()
    servicio = q(
        "SELECT id FROM servicios WHERE fecha=%s AND reunion=%s",
        (fecha, reunion),
        one=True,
    )
    if servicio:
        run("DELETE FROM servicios WHERE id=%s", (servicio["id"],))
        audit(servicio["id"], "vaciar")
    db.commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
    )
