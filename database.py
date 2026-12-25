"""Database access. SQLite for local development; PostgreSQL for deployment."""
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS students (
        id TEXT PRIMARY KEY, owner_id TEXT NOT NULL,
        name TEXT NOT NULL, grade INTEGER NOT NULL CHECK (grade BETWEEN 1 AND 12),
        created_at TEXT NOT NULL, UNIQUE(owner_id, name, grade)
    )""",
    """CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY, student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('user','assistant')),
        content TEXT NOT NULL, created_at TEXT NOT NULL, ordinal INTEGER NOT NULL,
        UNIQUE(conversation_id, ordinal)
    )""",
    "CREATE INDEX IF NOT EXISTS idx_conversations_student ON conversations(student_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_students_owner ON students(owner_id)",
]

_last_ts = 0
_ts_lock = threading.Lock()

def now():
    global _last_ts
    with _ts_lock:
        current = time.time_ns() // 1_000
        if current <= _last_ts:
            current = _last_ts + 1
        _last_ts = current
    seconds, micros = divmod(current, 1_000_000)
    return datetime.fromtimestamp(seconds, tz=timezone.utc).replace(microsecond=micros).isoformat(timespec="microseconds")

def uid():
    return str(uuid4())

class ConflictError(Exception):
    """The conversation changed while the provider was generating a reply."""

class Database:
    def __init__(self, database_url, sqlite_path):
        self.url = database_url.strip()
        self.path = Path(sqlite_path)
        self.postgres = bool(self.url)
        if self.postgres:
            if not self.url.startswith(("postgresql://", "postgres://")):
                raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.")
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connection(self):
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            connection = psycopg.connect(self.url, row_factory=dict_row, connect_timeout=10)
        else:
            connection = sqlite3.connect(self.path, timeout=10)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def execute(self, connection, sql, args=()):
        return connection.execute(sql.replace("?", "%s") if self.postgres else sql, args)

    def init(self):
        with self.connection() as conn:
            if not self.postgres:
                conn.execute("PRAGMA journal_mode = WAL")
            for sql in SCHEMA:
                self.execute(conn, sql)
            # Supabase exposes public-schema tables through its data API by default.
            # With RLS enabled and no policies, public API roles cannot read these
            # tables; the direct PostgreSQL table owner used by Flask still can.
            if self.postgres:
                for table in ("students", "conversations", "messages"):
                    self.execute(conn, f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")

    def create_conversation(self, owner, name, grade):
        timestamp, conversation_id = now(), uid()
        with self.connection() as conn:
            self.execute(conn, """INSERT INTO students (id, owner_id, name, grade, created_at)
                VALUES (?, ?, ?, ?, ?) ON CONFLICT(owner_id, name, grade) DO NOTHING""",
                (uid(), owner, name, grade, timestamp))
            student = self.execute(conn,
                "SELECT id FROM students WHERE owner_id = ? AND name = ? AND grade = ?",
                (owner, name, grade)).fetchone()
            self.execute(conn, """INSERT INTO conversations (id, student_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)""",
                (conversation_id, student["id"], "New conversation", timestamp, timestamp))
        return self.get_conversation(owner, conversation_id)

    def list_conversations(self, owner):
        with self.connection() as conn:
            rows = self.execute(conn, """SELECT c.id, c.title, c.created_at, c.updated_at,
                s.name, s.grade FROM conversations c JOIN students s ON c.student_id = s.id
                WHERE s.owner_id = ? ORDER BY c.updated_at DESC, c.id DESC""", (owner,)).fetchall()
            return [dict(row) for row in rows]

    def get_conversation(self, owner, conversation_id):
        with self.connection() as conn:
            row = self.execute(conn, """SELECT c.id, c.title, c.created_at, c.updated_at,
                c.version, s.name, s.grade FROM conversations c JOIN students s ON c.student_id = s.id
                WHERE s.owner_id = ? AND c.id = ?""", (owner, conversation_id)).fetchone()
            if not row:
                return None
            result = dict(row)
            # The version snapshot bounds messages, even if another request commits mid-read.
            messages = self.execute(conn, """SELECT id, role, content, created_at FROM messages
                WHERE conversation_id = ? AND ordinal <= ? ORDER BY ordinal""",
                (conversation_id, result["version"] * 2)).fetchall()
            result["messages"] = [dict(message) for message in messages]
            return result

    def save_turn(self, owner, conversation_id, version, question, answer):
        """Atomically store the question/reply and use optimistic concurrency control."""
        timestamp = now()
        title = " ".join(question.split())
        if len(title) > 49:
            title = title[:46] + "..."
        with self.connection() as conn:
            changed = self.execute(conn, """UPDATE conversations SET
                title = CASE WHEN version = 0 THEN ? ELSE title END,
                updated_at = ?, version = version + 1
                WHERE id = ? AND version = ? AND student_id IN
                (SELECT id FROM students WHERE owner_id = ?)""",
                (title, timestamp, conversation_id, version, owner))
            if changed.rowcount != 1:
                raise ConflictError()
            for index, (role, content) in enumerate((("user", question), ("assistant", answer)), 1):
                self.execute(conn, """INSERT INTO messages
                    (id, conversation_id, role, content, created_at, ordinal) VALUES (?, ?, ?, ?, ?, ?)""",
                    (uid(), conversation_id, role, content, now(), version * 2 + index))
        return self.get_conversation(owner, conversation_id)
