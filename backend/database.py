import json
import os

import pymysql
from dotenv import load_dotenv
from flask import g
from pymysql.cursors import DictCursor

load_dotenv()


class DatabaseConfigurationError(RuntimeError):
    pass


def get_db():
    if "db" not in g:
        user = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        missing = [
            name for name, value in (("DB_USER", user), ("DB_PASSWORD", password))
            if not value
        ]
        if missing:
            raise DatabaseConfigurationError(
                f"Falta configurar las variables requeridas: {', '.join(missing)}."
            )
        connection_options = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", "3306")),
            "user": user,
            "password": password,
            "database": os.getenv("DB_NAME", "cmb_audiovisuales"),
            "charset": "utf8mb4",
            "cursorclass": DictCursor,
            "autocommit": False,
        }
        if os.getenv("DB_SSL") == "1":
            ssl_ca = os.getenv("DB_SSL_CA")
            if not ssl_ca:
                raise DatabaseConfigurationError(
                    "DB_SSL=1 requiere configurar DB_SSL_CA para verificar el certificado."
                )
            connection_options["ssl"] = {"ca": ssl_ca}
        g.db = pymysql.connect(**connection_options)
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def q(sql, args=None, *, one=False):
    with get_db().cursor() as c:
        c.execute(sql, args)
        return c.fetchone() if one else c.fetchall()


def run(sql, args=None):
    with get_db().cursor() as c:
        c.execute(sql, args)
        return c.lastrowid


def audit(servicio_id, accion, detalle=None):
    run(
        "INSERT INTO historial (servicio_id, accion, detalle) VALUES (%s,%s,%s)",
        (servicio_id, accion, json.dumps(detalle, default=str)),
    )