"""BrightPath — Flask web app and JSON API."""
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException

from ai_service import AIError, DemoTutor, GeminiTutor
from database import ConflictError, Database

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)

def local_secret(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / ".session-secret"
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(secrets.token_hex(32))
        path.chmod(0o600)
    except FileExistsError:
        pass
    return path.read_text(encoding="utf-8").strip()

class RateLimiter:
    """Small per-browser limit for this single-process demo deployment."""
    def __init__(self, limit=12, seconds=60):
        self.limit, self.seconds = limit, seconds
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def allowed(self, key):
        now = time.monotonic()
        with self.lock:
            # Periodically prune inactive owners to bound memory in a demo server.
            if len(self.hits) > 500:
                for owner in list(self.hits):
                    if not self.hits[owner] or self.hits[owner][-1] <= now - self.seconds:
                        del self.hits[owner]
            if len(self.hits) >= 2000 and key not in self.hits:
                return False
            queue = self.hits[key]
            while queue and queue[0] <= now - self.seconds:
                queue.popleft()
            if len(queue) >= self.limit:
                return False
            queue.append(now)
            return True

def create_app(config=None, tutor=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATA_DIR=str(ROOT / "data"),
        DATABASE_URL=os.getenv("DATABASE_URL", ""),
        SECRET_KEY=os.getenv("APP_SECRET") or None,
        AI_MODE=(os.getenv("AI_MODE") or ("gemini" if os.getenv("GEMINI_API_KEY") else "demo")).lower(),
        GEMINI_API_KEY=os.getenv("GEMINI_API_KEY", ""),
        GEMINI_MODEL=(os.getenv("GEMINI_MODEL") or "").strip() or "gemini-3.5-flash-lite",
        MAX_CONTENT_LENGTH=16384,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30,
    )
    if config:
        app.config.update(config)
    if app.config["SESSION_COOKIE_SECURE"] and not app.config["DATABASE_URL"].strip():
        raise ValueError("Set DATABASE_URL to persistent PostgreSQL for the production deployment.")
    if not app.config["SECRET_KEY"]:
        if app.config["SESSION_COOKIE_SECURE"]:
            raise ValueError("Set a persistent APP_SECRET when using secure production cookies.")
        app.config["SECRET_KEY"] = local_secret(Path(app.config["DATA_DIR"]))
    db = Database(app.config["DATABASE_URL"], Path(app.config["DATA_DIR"]) / "brightpath.sqlite3")
    db.init()
    if tutor is None:
        if app.config["AI_MODE"] == "gemini":
            tutor = GeminiTutor(app.config["GEMINI_API_KEY"], app.config["GEMINI_MODEL"])
        elif app.config["AI_MODE"] == "demo":
            tutor = DemoTutor()
        else:
            raise ValueError("AI_MODE must be demo or gemini")
    app.extensions["brightpath_db"] = db
    app.extensions["brightpath_tutor"] = tutor
    limiter = RateLimiter()

    def fail(message, status):
        return jsonify({"error": message}), status

    def owner_id():
        if "owner_id" not in session:
            session["owner_id"] = secrets.token_urlsafe(24)
            session.permanent = True
        return session["owner_id"]

    @app.before_request
    def protect_json():
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.headers.get("Sec-Fetch-Site") == "cross-site":
                return fail("Cross-site requests are not allowed.", 403)
            if not request.is_json:
                return fail("Send JSON with Content-Type: application/json.", 415)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self'; "
            "style-src 'self'; img-src 'self' data:; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if request.path.startswith("/api/") or request.path == "/":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.route("/")
    def index():
        owner_id()
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "mode": tutor.mode, "ai_configured": tutor.configured})

    @app.get("/api/conversations")
    def conversations():
        return jsonify({"conversations": db.list_conversations(owner_id())})

    @app.post("/api/conversations")
    def create_conversation():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return fail("Enter a valid student name and grade.", 400)
        name = data.get("name")
        grade = data.get("grade")
        if not isinstance(name, str) or not (1 <= len(name.strip()) <= 60) or any(ord(c) < 32 for c in name):
            return fail("Enter a student name between 1 and 60 characters.", 400)
        if type(grade) is not int or not 1 <= grade <= 12:
            return fail("Select a grade from 1 to 12.", 400)
        owner = owner_id()
        if len(db.list_conversations(owner)) >= 100:
            return fail("This browser has reached the 100-conversation demo limit.", 429)
        return jsonify({"conversation": db.create_conversation(owner, name.strip(), grade)}), 201

    @app.get("/api/conversations/<conversation_id>")
    def conversation(conversation_id):
        result = db.get_conversation(owner_id(), conversation_id)
        if result is None:
            return fail("Conversation not found.", 404)
        return jsonify({"conversation": result})

    @app.post("/api/conversations/<conversation_id>/messages")
    def send_message(conversation_id):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("question"), str):
            return fail("Enter a question.", 400)
        question = data["question"].strip()
        if not question or len(question) > 1500:
            return fail("Enter a question between 1 and 1500 characters.", 400)
        owner = owner_id()
        current = db.get_conversation(owner, conversation_id)
        if current is None:
            return fail("Conversation not found.", 404)
        if current["version"] >= 100:
            return fail("This conversation has reached 100 questions. Start a new conversation.", 429)
        if not limiter.allowed(owner):
            return fail("Too many questions. Please wait a minute and try again.", 429)
        try:
            answer = tutor.answer(current["grade"], current["messages"], question)
        except AIError as error:
            return fail(str(error), error.status)
        try:
            updated = db.save_turn(owner, conversation_id, current["version"], question, answer)
        except ConflictError:
            return fail("Another message was saved first. Reopen the conversation and try again.", 409)
        return jsonify({"conversation": updated}), 201

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return fail("Request could not be processed." if error.code != 413 else "Request is too large.", error.code)
        return error

    @app.errorhandler(Exception)
    def unexpected(error):
        # Log only the class; never send stack traces, API keys or DB URLs to the browser.
        app.logger.error("Request failed: %s", type(error).__name__)
        if request.path.startswith("/api/"):
            return fail("Something went wrong on the server. Please try again.", 500)
        return "Something went wrong on the server.", 500
    return app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
