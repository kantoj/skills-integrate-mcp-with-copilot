import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from src.app import TeacherLogin, app, login, require_teacher


TEST_AUTH_SETTINGS = {
    "TEACHER_USERNAME": "teacher",
    "TEACHER_PASSWORD": "correct-horse",
    "TEACHER_SESSION_SECRET": "test-session-secret-with-at-least-32-bytes",
}


class TeacherAuthTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, TEST_AUTH_SETTINGS, clear=True)
        self.environment.start()

    def tearDown(self):
        self.environment.stop()

    def test_valid_login_returns_a_session_accepted_by_mutation_guard(self):
        result = login(TeacherLogin(username="teacher", password="correct-horse"))

        self.assertEqual(result["token_type"], "bearer")
        self.assertEqual(result["expires_in"], 8 * 60 * 60)
        self.assertIsNone(require_teacher(f"Bearer {result['access_token']}"))

    def test_invalid_login_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            login(TeacherLogin(username="teacher", password="wrong-password"))

        self.assertEqual(error.exception.status_code, 401)

    def test_missing_auth_configuration_disables_login_and_mutations(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as login_error:
                login(TeacherLogin(username="teacher", password="correct-horse"))
            with self.assertRaises(HTTPException) as mutation_error:
                require_teacher("Bearer invalid")

        self.assertEqual(login_error.exception.status_code, 503)
        self.assertEqual(mutation_error.exception.status_code, 503)

    def test_invalid_session_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            require_teacher("Bearer 1.invalid")

        self.assertEqual(error.exception.status_code, 401)

    def test_signup_and_unregister_routes_require_teacher_auth(self):
        protected_paths = {
            "/activities/{activity_name}/signup",
            "/activities/{activity_name}/unregister",
        }
        protected_routes = [
            route for route in app.routes
            if getattr(route, "path", None) in protected_paths
        ]

        self.assertEqual(len(protected_routes), 2)
        for route in protected_routes:
            dependencies = [dependency.call for dependency in route.dependant.dependencies]
            self.assertIn(require_teacher, dependencies)


if __name__ == "__main__":
    unittest.main()
