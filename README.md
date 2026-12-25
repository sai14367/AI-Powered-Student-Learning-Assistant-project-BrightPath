# BrightPath — AI-Powered Student Learning Assistant

BrightPath is a full-stack AI tutoring web application built with Flask, SQLite/PostgreSQL, and the Google Gemini REST API. Students enter their name and school grade (Grades 1–12), ask questions, receive grade-appropriate explanations, and revisit past conversations from a persistent history sidebar.

By default, the app can run out of the box in offline practice mode (`AI_MODE=demo`) with scripted responses for quick local testing, or in live AI mode (`AI_MODE=gemini`) using a Google Gemini API key.

## Features

- **Grade-Aware Tutoring (Grades 1–12):** Tailors explanations and examples to the selected student's grade level while maintaining recent conversation context for follow-up questions.
- **Responsive Chat UI:** Clean desktop and mobile interface with suggested prompts, Enter-to-send shortcut, loading indicators, input validation, and retry-friendly error handling that preserves unsent text.
- **Conversation History Sidebar:** Create new conversations and reopen earlier threads with student name, grade, local timestamp, and auto-generated titles derived from the first question.
- **Dual Database Support:** Uses SQLite automatically for local development and PostgreSQL (such as Supabase or another managed Postgres instance) for persistent cloud hosting.
- **Session Isolation & Security:** Uses signed HTTP-only session cookies to separate browser sessions, keeps API keys strictly server-side, uses parameterized SQL queries, renders responses as plain text, and enforces basic rate limiting.

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | HTML, CSS, JavaScript, Jinja2 | Lightweight, responsive UI with no frontend build step |
| Backend | Python 3.12, Flask | REST API endpoints, validation, session handling, and static serving |
| Database | SQLite (local), PostgreSQL (production) | Persistent storage for students, conversations, and messages |
| AI Provider | Google Gemini REST API | Grade-tailored explanations with multi-turn context |
| Deployment | Gunicorn + Render (`render.yaml`) | Single-origin web service deployment |
| Testing | Python `unittest`, optional Playwright | Automated API/unit tests and optional browser/database smoke tests |

## Quick Start

### Prerequisites

- Python 3.12
- Git

### Windows (PowerShell)

Clone the repository and set up the virtual environment inside `student-learning-assistant`:

```powershell
git clone https://github.com/sai14367/AI-Powered-Student-Learning-Assistant-project-BrightPath.git
cd AI-Powered-Student-Learning-Assistant-project-BrightPath
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

Alternatively, you can double-click `run_windows.bat` to set up and start the server automatically.

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser, enter a name and grade, click **New conversation**, and start asking questions.

### macOS / Linux

```bash
git clone https://github.com/sai14367/AI-Powered-Student-Learning-Assistant-project-BrightPath.git
cd AI-Powered-Student-Learning-Assistant-project-BrightPath
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

## Configuration & AI Modes

Configuration is loaded from environment variables or a local `.env` file (copied from `.env.example`):

```env
AI_MODE=demo
GEMINI_API_KEY=
GEMINI_MODEL=
DATABASE_URL=
APP_SECRET=
COOKIE_SECURE=false
PORT=5000
```

### Live Gemini Mode

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Update your local `.env` file:
   ```env
   AI_MODE=gemini
   GEMINI_API_KEY=your_actual_gemini_api_key
   ```
3. Restart the Flask server. When `GEMINI_MODEL` is left blank, the backend automatically discovers an available stable Flash text model via Gemini's `ListModels` API (or you can specify a supported model ID explicitly).
4. Optional direct provider check (makes live API calls):
   ```powershell
   .\.venv\Scripts\python.exe -m tests.live_gemini
   ```

In `AI_MODE=gemini`, errors from the upstream provider are surfaced cleanly without silently falling back to scripted responses.

### Offline Practice Mode (`AI_MODE=demo`)

When `AI_MODE=demo` is active (no API key required), the app serves clearly labeled scripted responses for sample topics (gravity, photosynthesis, fractions, and the water cycle) with grade-level variations and follow-up support so the UI, database, and error handling can be explored offline.

## Architecture

```text
          Student Browser
      HTML / CSS / JavaScript
                |
          HTTP / JSON API
                |
       Flask Server (app.py)
         /              \
        /                \
 Database Layer        Tutor Service
 (database.py)         (ai_service.py)
        |                   |
 SQLite / PostgreSQL   Gemini REST API
 Students, chats,      Grade prompt + recent
 messages, timestamps  chat turns (no name)
```

A single Flask server serves both the frontend template/assets and the JSON API on the same origin.

### Request Flow

1. The browser sends a `POST` request with the student's question to `/api/conversations/<conversation_id>/messages`.
2. Flask validates the session cookie, cross-site headers, conversation ownership, input payload, and rate limit.
3. `database.py` loads the student's grade and conversation history.
4. `ai_service.py` builds a grade-specific system prompt along with up to the 6 most recent question/reply pairs (12 messages) and the new question. Student names are omitted from the AI prompt payload.
5. Gemini returns the explanation (the API key is sent server-side via HTTP headers).
6. Both the user message and assistant response are persisted in a single database transaction with an incremented conversation `version` to guard against concurrent writes.
7. If generation fails, no partial turn is saved and the unsent input remains available for retry.

### Database Schema

```text
students
  id (PK), owner_id, name, grade, created_at
  UNIQUE(owner_id, name, grade)
      1
      |
      N
conversations
  id (PK), student_id (FK), title, created_at, updated_at, version
      1
      |
      N
messages
  id (PK), conversation_id (FK), role, content, created_at, ordinal
  UNIQUE(conversation_id, ordinal)
```

Tables are created automatically on startup. All timestamps are stored as UTC ISO-8601 strings and rendered in the browser's local timezone. On PostgreSQL, row-level security is enabled on tables without public policies, as the backend connects directly via its server role.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serve the chat web interface |
| `GET` | `/api/health` | Return service status and active AI mode |
| `GET` | `/api/conversations` | List conversations for the current browser session |
| `POST` | `/api/conversations` | Create a new conversation (`{"name": "...", "grade": 1..12}`) |
| `GET` | `/api/conversations/<conversation_id>` | Fetch conversation metadata and message history |
| `POST` | `/api/conversations/<conversation_id>/messages` | Submit a question (`{"question": "..."}`) and store the reply |

## Deployment (Render + PostgreSQL)

Because ephemeral local filesystems on free cloud hosts reset on redeploy or idle spin-down, production deployments should configure a managed PostgreSQL database (`DATABASE_URL`) and a persistent `APP_SECRET`.

### Using Render Blueprint (`render.yaml`)

1. Create a PostgreSQL database (e.g., on Supabase using the Session Pooler connection string with `?sslmode=require`).
2. Connect this repository in [Render](https://dashboard.render.com) as a **Blueprint** using the included `render.yaml`, or create a **Web Service** manually:
   - **Runtime:** Python
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app`
   - **Health check path:** `/api/health`
3. Set the required environment variables:
   - `AI_MODE=gemini`
   - `GEMINI_API_KEY=<your-key>`
   - `GEMINI_MODEL=` (optional; set a model ID or leave blank for auto-discovery)
   - `DATABASE_URL=<postgresql-connection-string>`
   - `APP_SECRET=<random-hex-secret>` (generate with `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `COOKIE_SECURE=true`

## Testing

### Unit & API Tests

Run the test suite (no live Gemini API key required):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The 15 tests cover app health, input validation, cross-site request checks, grade-level prompt differences, conversation isolation, session persistence across restarts, concurrency conflict handling (`409`), rate limiting (`429`), error recovery, model discovery, and mocked Gemini HTTP payloads.

### Optional Browser Smoke Test (Playwright)

With the Flask server running locally in one terminal:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/browser_smoke.py
```

### Optional PostgreSQL Smoke Test

Using an empty test PostgreSQL database (`TEST_DATABASE_URL`):

```powershell
.\.venv\Scripts\python.exe -m tests.postgres_smoke
```

## Project Structure

```text
student-learning-assistant/
├── app.py                 # Flask server, API routes, session & security checks
├── ai_service.py          # Gemini REST integration and offline demo tutor
├── database.py            # SQLite / PostgreSQL schema and persistence layer
├── templates/
│   └── index.html         # Chat UI template
├── static/
│   ├── app.js             # Frontend state, API calls, and rendering
│   └── style.css          # Responsive layout and styling
├── tests/
│   ├── test_app.py        # Unit and API tests
│   ├── browser_smoke.py   # Optional Playwright end-to-end check
│   ├── live_gemini.py     # Optional live Gemini API check
│   └── postgres_smoke.py  # Optional PostgreSQL persistence check
├── docs/                  # Supporting notes and reports
├── requirements.txt       # Python dependencies
├── render.yaml            # Render deployment blueprint
├── run_windows.bat        # Windows setup and launch helper
├── .env.example           # Environment variable template
├── .python-version        # Python version pin (3.12)
├── .gitignore
└── README.md
```

## Security & Scope Notes

- Secrets (`.env`, API keys, database URLs) are excluded from version control and never exposed to the client.
- Session separation relies on signed browser cookies (`owner_id`) rather than full user accounts/passwords, so history is tied to the browser session.
- Rate limiting is tracked in memory per server process.
- Message context sent to Gemini is capped at the 12 most recent messages while full conversation history remains stored in the database.
