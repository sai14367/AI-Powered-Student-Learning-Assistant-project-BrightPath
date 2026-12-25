"""Optional: set TEST_DATABASE_URL to an EMPTY disposable PostgreSQL database."""
import os
from uuid import uuid4
from app import create_app
from ai_service import DemoTutor

def main():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        raise SystemExit("Set TEST_DATABASE_URL to a disposable PostgreSQL database connection string.")
    config = {"TESTING": True, "DATABASE_URL": url, "SECRET_KEY": "postgres-smoke", "SESSION_COOKIE_SECURE": False}
    first = create_app(config, DemoTutor()).test_client()
    created = first.post("/api/conversations", json={"name": "Test-" + uuid4().hex[:8], "grade": 8})
    assert created.status_code == 201, created.get_json()
    cid = created.get_json()["conversation"]["id"]
    reply = first.post(f"/api/conversations/{cid}/messages", json={"question": "Explain gravity."})
    assert reply.status_code == 201, reply.get_json()
    assert "9.8" in reply.get_json()["conversation"]["messages"][1]["content"]
    assert len(first.get("/api/conversations").get_json()["conversations"]) == 1
    # Verify a new app instance using the same PostgreSQL DB retrieves stored data.
    second = create_app(config, DemoTutor()).test_client()
    second.set_cookie("session", first.get_cookie("session").value)
    assert len(second.get(f"/api/conversations/{cid}").get_json()["conversation"]["messages"]) == 2
    print("PASS: PostgreSQL schema, student creation, message persistence, restart and history retrieval.")

if __name__ == "__main__":
    main()
