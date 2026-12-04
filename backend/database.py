import json
import os

import pymysql
from dotenv import load_dotenv
from flask import g
from pymysql.cursors import DictCursor

load_dotenv()


def get_db():
    if "db" not in g:
        connection_options = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", "3306")),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD", ""),
            "database": os.getenv("DB_NAME", "cmb_audiovisuales"),
            "charset": "utf8mb4",
            "cursorclass": DictCursor,
            "autocommit": False,
        }
        if os.getenv("DB_SSL") == "1":
            connection_options["ssl"] = {}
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