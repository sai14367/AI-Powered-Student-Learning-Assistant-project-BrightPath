"""Run: python -m unittest discover -s tests -v"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from ai_service import AIError, DemoTutor, GeminiTutor, build_payload
from app import create_app
from database import ConflictError

class TutorStub:
    mode = "gemini"
    configured = True
    def __init__(self):
        self.calls = []
        self.error = None
    def answer(self, grade, messages, question):
        self.calls.append((grade, messages, question))
        if self.error:
            raise self.error
        return f"Grade {grade}: explanation of {question}. What do you think?"

class AppTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = {"TESTING": True, "DATA_DIR": self.temp.name, "DATABASE_URL": "",
                       "SECRET_KEY": "unit-test-key", "SESSION_COOKIE_SECURE": False,
                       "AI_MODE": "demo"}
        self.tutor = TutorStub()
        self.app = create_app(self.config, self.tutor)
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def create(self, name="Anjali", grade=2, client=None):
        response = (client or self.client).post("/api/conversations", json={"name": name, "grade": grade})
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["conversation"]

    def send(self, cid, question):
        return self.client.post(f"/api/conversations/{cid}/messages", json={"question": question})

    def test_home_and_health(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"BrightPath", page.data)
        self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"])
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health, {"status": "ok", "mode": "gemini", "ai_configured": True})

    def test_student_creation_and_history(self):
        first = self.create()
        second = self.create(grade=8)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["grade"], 2)
        self.assertEqual(second["grade"], 8)
        history = self.client.get("/api/conversations").get_json()["conversations"]
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["id"], second["id"])
        self.assertIn("created_at", history[0])
        self.assertIn("updated_at", history[0])

    def test_send_persists_both_messages_and_context(self):
        convo = self.create()
        response = self.send(convo["id"], "What is gravity?")
        self.assertEqual(response.status_code, 201)
        saved = response.get_json()["conversation"]
        self.assertEqual(saved["title"], "What is gravity?")
        self.assertEqual([m["role"] for m in saved["messages"]], ["user", "assistant"])
        self.assertEqual(saved["messages"][0]["content"], "What is gravity?")
        self.assertIn("created_at", saved["messages"][1])
        response = self.send(convo["id"], "Can you give another example?")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.get_json()["conversation"]["messages"]), 4)
        grade, history, question = self.tutor.calls[-1]
        self.assertEqual(grade, 2)
        self.assertEqual(history[0]["content"], "What is gravity?")
        self.assertEqual(history[1]["role"], "assistant")
        self.assertEqual(question, "Can you give another example?")

    def test_grade_and_new_conversation_context_are_independent(self):
        first = self.create(grade=2)
        self.send(first["id"], "Explain gravity.")
        second = self.create(grade=8)
        self.send(second["id"], "Explain gravity.")
        grade, context, _ = self.tutor.calls[-1]
        self.assertEqual(grade, 8)
        self.assertEqual(context, [])
        self.assertEqual(self.tutor.calls[0][0], 2)

    def test_isolation_and_restart_persistence(self):
        cid = self.create()["id"]
        self.send(cid, "Hello")
        other = self.app.test_client()
        self.assertEqual(other.get(f"/api/conversations/{cid}").status_code, 404)
        self.assertEqual(other.post(f"/api/conversations/{cid}/messages", json={"question": "hi"}).status_code, 404)
        self.assertEqual(other.get("/api/conversations").get_json()["conversations"], [])
        # Same database and signing secret, but a freshly constructed Flask app.
        new_app = create_app(self.config, self.tutor)
        new_client = new_app.test_client()
        cookie = self.client.get_cookie("session")
        new_client.set_cookie("session", cookie.value)
        self.assertEqual(len(new_client.get(f"/api/conversations/{cid}").get_json()["conversation"]["messages"]), 2)

    def test_invalid_inputs_and_cross_site(self):
        for payload in [
            {"name": "", "grade": 2}, {"name": "a" * 61, "grade": 2}, {"name": "A", "grade": 13},
            {"name": "A", "grade": "2"}, {"name": "A", "grade": True}, ["A", 2]
        ]:
            self.assertEqual(self.client.post("/api/conversations", json=payload).status_code, 400)
        self.assertEqual(self.client.post("/api/conversations", data="bad").status_code, 415)
        self.assertEqual(self.client.post("/api/conversations", json={"name": "A", "grade": 2},
                          headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        cid = self.create()["id"]
        for question in ["", " ", "a" * 1501, 4, None]:
            self.assertEqual(self.send(cid, question).status_code, 400)
        self.assertEqual(self.send("missing", "A").status_code, 404)

    def test_error_preserves_database_for_retry(self):
        cid = self.create()["id"]
        self.tutor.error = AIError("AI quota exhausted", 429)
        response = self.send(cid, "Explain gravity")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(self.client.get(f"/api/conversations/{cid}").get_json()["conversation"]["messages"], [])
        self.tutor.error = None
        self.assertEqual(self.send(cid, "Explain gravity").status_code, 201)

    def test_concurrent_update_rejected(self):
        convo = self.create()
        with self.client.session_transaction() as sess:
            owner = sess["owner_id"]
        db = self.app.extensions["brightpath_db"]
        db.save_turn(owner, convo["id"], 0, "first", "answer")
        with self.assertRaises(ConflictError):
            db.save_turn(owner, convo["id"], 0, "second", "answer")
        current = db.get_conversation(owner, convo["id"])
        self.assertEqual(len(current["messages"]), 2)

    def test_rate_limit(self):
        cid = self.create()["id"]
        for i in range(12):
            self.assertEqual(self.send(cid, f"Question {i}").status_code, 201)
        self.assertEqual(self.send(cid, "One more").status_code, 429)

class AITest(unittest.TestCase):
    def test_grade_and_bounded_history_in_prompt(self):
        context = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"Message {i}"} for i in range(20)]
        low = build_payload(2, context, "Explain gravity.")
        high = build_payload(8, context, "Explain gravity.")
        self.assertIn("Grade 2", low["systemInstruction"]["parts"][0]["text"])
        self.assertIn("Avoid formulas", low["systemInstruction"]["parts"][0]["text"])
        self.assertIn("Grade 8", high["systemInstruction"]["parts"][0]["text"])
        self.assertIn("scientific", high["systemInstruction"]["parts"][0]["text"])
        self.assertEqual(len(low["contents"]), 13)
        self.assertEqual(low["contents"][0]["parts"][0]["text"], "Message 8")
        self.assertEqual(low["contents"][1]["role"], "model")
        self.assertEqual(low["contents"][-1]["parts"][0]["text"], "Explain gravity.")

    def test_provider_http_contract(self):
        tutor = GeminiTutor("dummy-key", "gemini-test")
        with patch("ai_service.urlopen") as open_mock:
            response = open_mock.return_value.__enter__.return_value
            response.read.return_value = json.dumps({"candidates": [{"content": {"parts": [{"text": "Thinking", "thought": True}, {"text": "Gravity is a pull."}]}, "finishReason": "STOP"}]})
            result = tutor.answer(2, [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}], "Explain gravity.")
            self.assertEqual(result, "Gravity is a pull.")
            req = open_mock.call_args.args[0]
            self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent")
            self.assertEqual(req.get_header("X-goog-api-key"), "dummy-key")
            self.assertNotIn("dummy-key", req.full_url)
            payload = json.loads(req.data)
            self.assertEqual([x["role"] for x in payload["contents"]], ["user", "model", "user"])

    def test_model_discovery(self):
        tutor = GeminiTutor("dummy-key")
        with patch.object(tutor, "request", return_value={"models": [
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-9.0-flash-preview", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-12.0-flash-image", "supportedGenerationMethods": ["generateContent"]}
        ]}) as mocked:
            self.assertEqual(tutor.discover_model(), "gemini-3.8-flash")
            self.assertEqual(tutor.discover_model(), "gemini-3.8-flash")
            self.assertEqual(mocked.call_count, 1)

    def test_model_discovery_fallback_on_transient_failure(self):
        tutor = GeminiTutor("dummy-key")
        def fake_request(path, payload=None, timeout=40):
            if path.startswith("/models?"):
                return {"models": [
                    {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                ]}
            if "gemini-3.8-flash" in path:
                raise AIError("The AI service could not answer right now.", 502)
            return {"candidates": [{"content": {"parts": [{"text": "Gravity pulls objects together."}]}, "finishReason": "STOP"}]}
        with patch.object(tutor, "request", side_effect=fake_request):
            self.assertEqual(tutor.answer(2, [], "Explain gravity."), "Gravity pulls objects together.")
            self.assertEqual(tutor.model, "gemini-3.5-flash-lite")

    def test_provider_errors_and_missing_key(self):
        with self.assertRaises(AIError) as error:
            GeminiTutor("", "gemini-test").answer(2, [], "Gravity")
        self.assertEqual(error.exception.status, 503)
        tutor = GeminiTutor("dummy-key", "gemini-test")
        with patch("ai_service.urlopen", side_effect=HTTPError("https://example.test", 429, "quota", {}, None)):
            with self.assertRaises(AIError) as e:
                tutor.answer(2, [], "Gravity")
            self.assertEqual(e.exception.status, 429)
        with patch.object(tutor, "request", return_value={"promptFeedback": {"blockReason": "SAFETY"}}):
            with self.assertRaises(AIError) as e:
                tutor.answer(2, [], "Gravity")
            self.assertEqual(e.exception.status, 422)

    def test_offline_grade_difference_and_followup(self):
        tutor = DemoTutor()
        young = tutor.answer(2, [], "Explain gravity.")
        older = tutor.answer(8, [], "Explain gravity.")
        self.assertNotEqual(young, older)
        self.assertIn("Earth pulls", young)
        self.assertIn("9.8", older)
        self.assertIn("gravity", tutor.answer(8, [{"role": "user", "content": "Gravity"}], "Give another example.").lower())
        self.assertIn("Offline practice mode", tutor.answer(8, [], "What is a triangle?"))

if __name__ == "__main__":
    unittest.main()
