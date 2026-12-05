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
        host = os.getenv("DB_HOST")
        port_value = os.getenv("DB_PORT")
        user = os.getenv("DB_USERNAME")
        password = os.getenv("DB_PASSWORD")
        database = os.getenv("DB_DATABASE")
        missing = [
            name for name, value in (
                ("DB_HOST", host),
                ("DB_PORT", port_value),
                ("DB_USERNAME", user),
                ("DB_PASSWORD", password),
                ("DB_DATABASE", database),
            )
            if not value
        ]
        if missing:
            raise DatabaseConfigurationError(
                f"Falta configurar las variables requeridas: {', '.join(missing)}."
            )
        try:
            port = int(port_value)
        except ValueError as error:
            raise DatabaseConfigurationError("DB_PORT debe ser un puerto válido.") from error
        if not 1 <= port <= 65535:
            raise DatabaseConfigurationError("DB_PORT debe estar entre 1 y 65535.")

        connection_options = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
            "charset": "utf8mb4",
            "cursorclass": DictCursor,
            "autocommit": False,
        }
        ssl_mode = os.getenv("DB_SSL", "0")
        if ssl_mode not in {"0", "1"}:
            raise DatabaseConfigurationError("DB_SSL debe ser 0 o 1.")
        if ssl_mode == "1":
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