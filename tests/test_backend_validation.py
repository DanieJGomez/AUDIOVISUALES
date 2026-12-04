import sys
import unittest
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app import validate_service_payload


def payload(assignments):
    return {
        "fecha": "2026-12-03",
        "reunion": "first",
        "asignaciones": assignments,
        "tareas": [],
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


if __name__ == "__main__":
    unittest.main()
