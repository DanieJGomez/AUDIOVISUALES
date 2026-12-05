import os
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

import app as backend_app
from app import validate_service_payload
from database import DatabaseConfigurationError


def payload(assignments, tasks=None):
    return {
        "fecha": "2026-12-03",
        "reunion": "first",
        "asignaciones": assignments,
        "tareas": tasks or [],
    }


class AssignmentValidationTests(unittest.TestCase):
    def test_requires_an_allowed_segment(self):
        self.assertIn("datos no válidos", validate_service_payload(payload([
            {"puesto": "camera1", "persona": "Ana"},
        ])))
        self.assertIn("datos no válidos", validate_service_payload(payload([
            {"puesto": "camera1", "segmento": "todo", "persona": "Ana"},
        ])))

    def test_allows_same_person_on_stage_and_lyrics(self):
        self.assertIsNone(validate_service_payload(payload([
            {"puesto": "stage", "segmento": "alabanza", "persona": "Ana"},
            {"puesto": "lyrics", "segmento": "alabanza", "persona": "ana"},
        ])))

    def test_rejects_same_person_on_other_posts_in_a_segment(self):
        error = validate_service_payload(payload([
            {"puesto": "stage", "segmento": "predica", "persona": "Ana"},
            {"puesto": "camera1", "segmento": "predica", "persona": " ana "},
        ]))
        self.assertEqual(
            error,
            "En predica una persona solo puede tener un puesto (salvo escena y pantallas).",
        )

    def test_shared_pair_does_not_allow_a_third_post(self):
        error = validate_service_payload(payload([
            {"puesto": "stage", "segmento": "alabanza", "persona": "Ana"},
            {"puesto": "lyrics", "segmento": "alabanza", "persona": "Ana"},
            {"puesto": "photo", "segmento": "alabanza", "persona": "Ana"},
        ]))
        self.assertIsNotNone(error)

    def test_rejects_posts_outside_the_allowlist(self):
        error = validate_service_payload(payload([
            {"puesto": "operator", "segmento": "alabanza", "persona": "Ana"},
        ]))
        self.assertIn("datos no válidos", error)

    def test_enforces_assignment_task_and_notice_limits(self):
        posts = ["stage", "lyrics", "camera1", "camera2", "photo", "mainCamera"]
        assignments = [
            {
                "puesto": posts[index % 6],
                "segmento": "alabanza" if index < 6 else "predica",
                "persona": f"Persona {index}",
            }
            for index in range(12)
        ]
        valid = payload(assignments)
        self.assertIsNone(validate_service_payload(valid))
        valid["asignaciones"].append({
            "puesto": "stage", "segmento": "alabanza", "persona": "Persona extra",
        })
        self.assertIn("12 asignaciones", validate_service_payload(valid))

        valid = payload([], tasks=[
            {"texto": f"Tarea {index}", "hecha": False} for index in range(50)
        ])
        self.assertIsNone(validate_service_payload(valid))
        valid["tareas"].append({"texto": "Tarea extra"})
        self.assertIn("50 tareas", validate_service_payload(valid))

        valid = payload([])
        valid["avisos"] = "a" * 2000
        self.assertIsNone(validate_service_payload(valid))
        valid["avisos"] += "a"
        self.assertIn("2000 caracteres", validate_service_payload(valid))


class ApiSecurityTests(unittest.TestCase):
    def setUp(self):
        backend_app.app.config["TESTING"] = True
        self.client = backend_app.app.test_client()

    def test_put_is_open_and_records_complete_previous_snapshot(self):
        snapshot = {
            "existe": True,
            "fecha": "2026-12-03",
            "reunion": "first",
            "hora_llegada": "07:00:00",
            "vestimenta": "Azul",
            "avisos": "Aviso",
            "asignaciones": [{
                "puesto": "camera1", "segmento": "alabanza", "persona": "Ana",
            }],
            "tareas": [{"texto": "Revisar cámara", "responsable": "Ana", "hecha": True}],
        }
        with (
            patch("app.service_snapshot", return_value=(snapshot, 4)),
            patch("app.get_db", return_value=Mock()),
            patch("app.q", return_value={"id": 4}),
            patch("app.run"),
            patch("app.audit") as audit,
        ):
            response = self.client.put("/api/servicio", json={
                "fecha": "2026-12-03",
                "reunion": "first",
                "asignaciones": [],
                "tareas": [],
            })

        self.assertEqual(response.status_code, 200)
        audit.assert_called_once_with(4, "guardar", snapshot)

    def test_delete_is_open_and_records_snapshot_before_removal(self):
        snapshot = {
            "existe": True,
            "fecha": "2026-12-03",
            "reunion": "first",
            "hora_llegada": "07:00:00",
            "vestimenta": "Azul",
            "avisos": "Aviso",
            "asignaciones": [],
            "tareas": [],
        }
        with (
            patch("app.service_snapshot", return_value=(snapshot, 4)),
            patch("app.get_db", return_value=Mock()),
            patch("app.run") as run,
            patch("app.audit") as audit,
        ):
            response = self.client.delete(
                "/api/servicio",
                query_string={"fecha": "2026-12-03", "reunion": "first"},
            )

        self.assertEqual(response.status_code, 200)
        audit.assert_called_once_with(4, "vaciar", snapshot)
        run.assert_called_once_with("DELETE FROM servicios WHERE id=%s", (4,))

    def test_history_returns_decoded_recent_entries(self):
        detail = (
            '{"existe":false,"fecha":"2026-12-03","reunion":"first",'
            '"hora_llegada":null,"vestimenta":null,"avisos":null,'
            '"asignaciones":[],"tareas":[]}'
        )
        with patch("app.q", side_effect=[
            None,
            [{"id": 2, "accion": "guardar", "detalle": detail, "creado_en": "2026-12-03 10:00:00"}],
        ]) as query:
            response = self.client.get(
                "/api/historial",
                query_string={"fecha": "2026-12-03", "reunion": "first"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["historial"][0]["detalle"]["existe"])
        self.assertIn("LIMIT 20", query.call_args_list[1].args[0])

    def test_service_list_accepts_valid_range_and_returns_counts(self):
        service = {
            "fecha": date(2026, 12, 3),
            "reunion": "first",
            "hora_llegada": timedelta(hours=7),
            "vestimenta": "Azul",
            "asignaciones_count": 7,
            "tareas_count": 3,
        }
        with patch("app.q", return_value=[service]) as query:
            response = self.client.get(
                "/api/servicios",
                query_string={"desde": "2026-12-01", "hasta": "2026-12-10"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["servicios"], [{
            "fecha": "2026-12-03",
            "reunion": "first",
            "hora_llegada": "07:00",
            "vestimenta": "Azul",
            "asignaciones_count": 7,
            "tareas_count": 3,
        }])
        self.assertEqual(query.call_args.args[1], (date(2026, 12, 1), date(2026, 12, 10)))
        self.assertIn("ORDER BY s.fecha DESC", query.call_args.args[0])

    def test_service_list_rejects_invalid_and_overlong_ranges(self):
        invalid_ranges = [
            {"desde": "2026-02-30", "hasta": "2026-03-01"},
            {"desde": "2025-01-01", "hasta": "2026-01-03"},
            {"desde": "2026-12-10", "hasta": "2026-12-01"},
        ]
        with patch("app.q") as query:
            for date_range in invalid_ranges:
                response = self.client.get("/api/servicios", query_string=date_range)
                self.assertEqual(response.status_code, 400)
                self.assertIsInstance(response.get_json(), dict)
        query.assert_not_called()

    def test_service_list_defaults_to_sixty_days_on_each_side(self):
        with patch("app.q", return_value=[]) as query:
            response = self.client.get("/api/servicios")

        today = date.today()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            query.call_args.args[1],
            (today - timedelta(days=60), today + timedelta(days=60)),
        )

    def test_undo_endpoint_restores_the_latest_snapshot_without_login(self):
        snapshot = {"existe": False, "fecha": "2026-12-03", "reunion": "first"}
        with (
            patch("app.q", return_value={"servicio_id": 4, "detalle": snapshot}),
            patch("app.get_db", return_value=Mock()),
            patch("app.service_snapshot", return_value=(
                {
                    "existe": True,
                    "fecha": "2026-12-03",
                    "reunion": "first",
                    "hora_llegada": None,
                    "vestimenta": None,
                    "avisos": None,
                    "asignaciones": [],
                    "tareas": [],
                },
                4,
            )),
            patch("app.audit"),
            patch("app.restore_snapshot") as restore,
        ):
            response = self.client.post(
                "/api/historial/deshacer",
                query_string={"fecha": "2026-12-03", "reunion": "first"},
            )

        self.assertEqual(response.status_code, 200)
        restore.assert_called_once_with(snapshot)

    def test_undo_after_delete_restores_the_deleted_program_snapshot(self):
        snapshot = {
            "existe": True,
            "fecha": "2026-12-03",
            "reunion": "first",
            "hora_llegada": "07:15:00",
            "vestimenta": "Azul",
            "avisos": "Aviso",
            "asignaciones": [{
                "puesto": "camera1", "segmento": "alabanza", "persona": "Ana",
            }],
            "tareas": [{"texto": "Revisar cámara", "responsable": "Ana", "hecha": True}],
        }
        with (
            patch("app.q", return_value={"servicio_id": 4, "detalle": snapshot}),
            patch("app.get_db", return_value=Mock()),
            patch("app.service_snapshot", return_value=(
                {
                    "existe": False,
                    "fecha": "2026-12-03",
                    "reunion": "first",
                    "hora_llegada": None,
                    "vestimenta": None,
                    "avisos": None,
                    "asignaciones": [],
                    "tareas": [],
                },
                None,
            )),
            patch("app.audit"),
            patch("app.restore_snapshot") as restore,
        ):
            response = self.client.post(
                "/api/historial/deshacer",
                query_string={"fecha": "2026-12-03", "reunion": "first"},
            )

        self.assertEqual(response.status_code, 200)
        restore.assert_called_once_with(snapshot)

    def test_restore_snapshot_reinstates_service_and_related_records(self):
        snapshot = {
            "existe": True,
            "fecha": "2026-12-03",
            "reunion": "first",
            "hora_llegada": "07:15:30",
            "vestimenta": "Azul",
            "avisos": "Aviso completo",
            "asignaciones": [{
                "puesto": "camera1", "segmento": "alabanza", "persona": "Ana",
            }],
            "tareas": [{"texto": "Revisar cámara", "responsable": "Ana", "hecha": True}],
        }
        with patch("app.run") as run, patch("app.q", return_value={"id": 8}):
            backend_app.restore_snapshot(snapshot)

        self.assertIn(("2026-12-03", "first", "07:15:30", "Azul", "Aviso completo"),
                      [call.args[1] for call in run.call_args_list if call.args[1]])
        self.assertIn((8, "camera1", "alabanza", "Ana"),
                      [call.args[1] for call in run.call_args_list if call.args[1]])
        self.assertIn((8, "Revisar cámara", "Ana", True),
                      [call.args[1] for call in run.call_args_list if call.args[1]])

    def test_returns_security_headers_and_json_for_oversized_requests(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(health.headers["X-Frame-Options"], "DENY")
        self.assertEqual(health.headers["Referrer-Policy"], "no-referrer")
        self.assertIn("max-age=", health.headers["Strict-Transport-Security"])
        self.assertEqual(health.headers["X-Robots-Tag"], "noindex, nofollow")

        response = self.client.put(
            "/api/servicio",
            data=" " * (64 * 1024 + 1),
            content_type="application/json",
            environ_base={"REMOTE_ADDR": "192.0.2.10"},
        )
        self.assertEqual(response.status_code, 413)
        self.assertIsInstance(response.get_json(), dict)

    def test_put_and_delete_share_a_30_per_minute_ip_limit(self):
        remote = {"REMOTE_ADDR": "192.0.2.11"}
        for _ in range(30):
            response = self.client.put("/api/servicio", json={}, environ_base=remote)
            self.assertEqual(response.status_code, 400)
        limited = self.client.delete(
            "/api/servicio",
            query_string={"fecha": "2026-12-03", "reunion": "first"},
            environ_base=remote,
        )
        self.assertEqual(limited.status_code, 429)
        self.assertIsInstance(limited.get_json(), dict)

    def test_reads_allow_300_per_minute_per_forwarded_ip(self):
        proxy = {
            "REMOTE_ADDR": "192.0.2.12",
            "HTTP_X_FORWARDED_FOR": "198.51.100.21",
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        for _ in range(300):
            response = self.client.get("/api/health", environ_base=proxy)
            self.assertEqual(response.status_code, 200)

        limited = self.client.get("/api/health", environ_base=proxy)
        other_visitor = self.client.get(
            "/api/health",
            environ_base={
                **proxy,
                "HTTP_X_FORWARDED_FOR": "198.51.100.22",
            },
        )
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(other_visitor.status_code, 200)

    def test_cors_only_allows_configured_origins(self):
        with patch.dict(os.environ, {
            "CORS_ALLOWED_ORIGINS": "https://frontend.example",
        }):
            allowed = self.client.get(
                "/api/health",
                headers={"Origin": "https://frontend.example"},
            )
            preflight = self.client.options(
                "/api/servicio",
                headers={
                    "Origin": "https://frontend.example",
                    "Access-Control-Request-Method": "PUT",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            blocked = self.client.get(
                "/api/health",
                headers={"Origin": "https://untrusted.example"},
            )
        self.assertEqual(
            allowed.headers.get("Access-Control-Allow-Origin"),
            "https://frontend.example",
        )
        self.assertIn("PUT", preflight.headers.get("Access-Control-Allow-Methods", ""))
        self.assertEqual(preflight.headers.get("Access-Control-Allow-Headers"), "Content-Type")
        self.assertIsNone(blocked.headers.get("Access-Control-Allow-Origin"))


class DatabaseConfigurationTests(unittest.TestCase):
    def test_database_credentials_are_required_without_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            with backend_app.app.app_context():
                with self.assertRaisesRegex(
                    DatabaseConfigurationError,
                    "DB_HOST, DB_PORT, DB_USERNAME, DB_PASSWORD, DB_DATABASE",
                ):
                    import database
                    database.get_db()

    def test_database_reads_tidb_connection_variables(self):
        import database

        with patch.dict(os.environ, {
            "DB_HOST": "tidb.example",
            "DB_PORT": "4000",
            "DB_USERNAME": "audiovisuales",
            "DB_PASSWORD": "test-password",
            "DB_DATABASE": "cmb_audiovisuales",
        }, clear=True):
            with patch("database.pymysql.connect") as connect:
                with backend_app.app.app_context():
                    database.get_db()
                options = connect.call_args.kwargs
        self.assertEqual(options["host"], "tidb.example")
        self.assertEqual(options["port"], 4000)
        self.assertEqual(options["user"], "audiovisuales")
        self.assertEqual(options["password"], "test-password")
        self.assertEqual(options["database"], "cmb_audiovisuales")

    def test_database_ssl_passes_the_configured_ca(self):
        import database

        with patch.dict(os.environ, {
            "DB_HOST": "tidb.example",
            "DB_PORT": "4000",
            "DB_USERNAME": "audiovisuales",
            "DB_PASSWORD": "test-password",
            "DB_DATABASE": "cmb_audiovisuales",
            "DB_SSL": "1",
            "DB_SSL_CA": "ca.pem",
        }, clear=True):
            with patch("database.pymysql.connect") as connect:
                with backend_app.app.app_context():
                    database.get_db()
                self.assertEqual(connect.call_args.kwargs["ssl"], {"ca": "ca.pem"})

    def test_database_ssl_refuses_to_disable_certificate_verification(self):
        import database

        with patch.dict(os.environ, {
            "DB_HOST": "tidb.example",
            "DB_PORT": "4000",
            "DB_USERNAME": "audiovisuales",
            "DB_PASSWORD": "test-password",
            "DB_DATABASE": "cmb_audiovisuales",
            "DB_SSL": "1",
        }, clear=True):
            with backend_app.app.app_context():
                with self.assertRaisesRegex(DatabaseConfigurationError, "DB_SSL_CA"):
                    database.get_db()


if __name__ == "__main__":
    unittest.main()
