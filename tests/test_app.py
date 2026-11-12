import unittest
from unittest.mock import patch

import app as app_module


class DummyCursor:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        self.query = query
        self.params = params

    def fetchall(self):
        return self.rows


class DummyConnection:
    def __init__(self, rows):
        self.rows = rows

    def cursor(self):
        return DummyCursor(self.rows)

    def close(self):
        pass


class ChatFallbackTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    def test_chat_returns_faq_answer_from_mysql_when_question_matches(self):
        faq_rows = [{"question": "What is the admission email address?", "answer": "You can email admissions@snpsu.edu.in."}]

        with patch.object(app_module, "get_db_connection", return_value=DummyConnection(faq_rows)):
            response = self.client.post("/api/chat", json={"message": "What is the admission email address?"})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["response"], "You can email admissions@snpsu.edu.in.")

    def test_chat_returns_fallback_when_ai_service_is_unavailable(self):
        with patch.object(app_module, "find_faq_answer", return_value=None), patch.object(app_module.genai, "Client", side_effect=RuntimeError("AI service unavailable")):
            response = self.client.post("/api/chat", json={"message": "Tell me about admissions."})

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("AI service is temporarily unavailable", payload["response"])


if __name__ == "__main__":
    unittest.main()
