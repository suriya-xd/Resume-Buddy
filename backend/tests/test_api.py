"""
API integration tests using FastAPI TestClient.
"""
import unittest
from fastapi.testclient import TestClient
from app.main import app


class TestApiEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.db.session import init_db
        init_db()
        cls.client = TestClient(app)

    def test_health(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_settings_flow(self):
        # Read default settings
        res = self.client.get("/settings")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("filename_prefix", data)
        self.assertIn("gemini_model_pass1", data)

        # Update setting
        update_res = self.client.put("/settings/filename_prefix", json={
            "value": "Suriya_K"
        })
        self.assertEqual(update_res.status_code, 200)
        self.assertEqual(update_res.json()["key"], "filename_prefix")

    def test_prompts_seeded(self):
        for kind in ["jd_analysis", "tailor", "repair"]:
            res = self.client.get(f"/prompts/{kind}")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["kind"], kind)
            self.assertIsNotNone(data["active"])
            self.assertGreaterEqual(data["active"]["version"], 1)
            self.assertTrue(len(data["active"]["content"]) > 10)
            self.assertTrue(len(data["versions"]) >= 1)

    def test_sessions_list_empty(self):
        res = self.client.get("/sessions")
        self.assertEqual(res.status_code, 200)
        self.assertIsInstance(res.json(), list)


if __name__ == "__main__":
    unittest.main()
