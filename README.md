# BrightPath — AI-Powered Student Learning Assistant

A full-stack learning web application built for the AI-Native Full Stack Developer practical assignment. Students select their name and school grade (1–12), ask questions, receive grade-appropriate explanations, and reopen earlier conversations.

**Important:** the project runs immediately in clearly labeled offline practice mode. To satisfy the actual AI integration requirement, configure a real Gemini API key and use `AI_MODE=gemini`. No personal API keys, cloud database passwords or deployment credentials are included. Offline responses are scripted and are not claimed to be AI-generated.

## 1. Features

- Student name and grade selection (Grades 1–12).
- Responsive chat interface with suggested questions, send button, Enter shortcut, and mobile sidebar.
- Real Gemini integration with grade-specific tutoring instructions and recent conversation context.
- Loading animation, input validation, friendly errors, preserved unsent text for retry.
- New conversation and history sidebar with student name, grade, date and conversation title (derived from the first question).
- Persistent students, conversations and messages with UTC timestamps.
- SQLite for local operation; PostgreSQL for persistent cloud deployment.
- Signed, HTTP-only session cookie separates conversations by browser.
- Server-side API key, parameterized SQL, text-only message rendering and basic request limiting.

## 2. Technology stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | HTML, CSS, JavaScript, Jinja template | Responsive, lightweight and no frontend build step |
| Backend | Python 3.12, Flask | Clear API endpoints, easy validation and debugging |
| Database | SQLite locally; PostgreSQL (Supabase or another managed provider) in production | Persistent relational data; foreign keys and transactions |
| AI | Google Gemini REST API | Real, configurable LLM with a grade-aware system prompt |
| Deployment | Render + Gunicorn | Single web service serves frontend and backend on the same origin |
| Tests | Python unittest, optional Playwright | API, database, provider contract and browser behavior |

## 3. Quick start (Windows)

Install Python 3.12 from https://www.python.org/downloads/ and Git from https://git-scm.com/downloads if needed.

1. Extract the ZIP.
2. Open the **student-learning-assistant** folder in VS Code.
3. Double-click **run_windows.bat** or open the terminal in that folder and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

4. Open http://127.0.0.1:5000 in Chrome or Edge. Keep the terminal open.
5. Select a first name and grade, click **New conversation**, and ask "Explain gravity."

If using Command Prompt instead of PowerShell, replace `Copy-Item .env.example .env` with `copy .env.example .env`. If `py` is unavailable, use `python -m venv .venv` with Python 3.12 installed.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

## 4. Enable live AI (required before submission)

1. Open Google AI Studio: https://aistudio.google.com/apikey
2. Create or obtain an API key for a Google project that has Gemini access. Check your project's usage/quota; calls can consume quota or incur charges.
3. Edit the local **.env** file (not .env.example):

```env
AI_MODE=gemini
GEMINI_API_KEY=YOUR_REAL_GEMINI_API_KEY
GEMINI_MODEL=
DATABASE_URL=
COOKIE_SECURE=false
```

4. Restart the Flask server (Ctrl+C, then run it again). The UI now shows **Gemini enabled**. This means a key has been supplied, not that a successful upstream call is guaranteed.
5. Ask "Explain gravity" using Grade 2 and then the same question in a new Grade 8 conversation. Try a follow-up such as "Can you give another example?" in the same conversation.
6. Optional direct provider check (two real calls; uses quota):

```powershell
.\.venv\Scripts\python.exe -m tests.live_gemini
```

The backend discovers an available stable Flash text model from Gemini's ListModels API when GEMINI_MODEL is blank. You can explicitly enter a model ID that your API key supports (copy it from the Gemini API model list or AI Studio). Do not put an API key in JavaScript, GitHub, screenshots or your video. If model discovery fails, specify a currently available model explicitly. In live mode the app never silently falls back to scripted answers.

### Practice mode (no API key required)

The offline mode demonstrates the interface, database and error handling with scripted explanations for gravity, photosynthesis, fractions and the water cycle. It has visibly different grade-level examples and a context-based gravity follow-up. Practice mode is not real LLM output and must not be presented as such.

## 5. Architecture

```text
          Student browser
      HTML/CSS/JavaScript UI
                |
          JSON HTTPS / HTTP
                |
       Flask API (app.py)
         /              \
        /                \
 Database layer        Tutor service
 (database.py)         (ai_service.py)
        |                   |
 SQLite / PostgreSQL   Gemini REST API
 Students, chats,      Grade prompt + recent
 messages, timestamps  chat turns (no name)
```

A single Flask server serves the frontend and API, so no separate CORS configuration or second deployment is required.

### How a question is processed

1. The browser sends a JSON POST to the messages endpoint for the selected conversation.
2. Flask checks the session, verifies conversation ownership, validates the question and rate limit.
3. The database returns the selected student's grade and earlier messages.
4. The backend constructs a system instruction using the grade and includes up to the six most recent successful question/reply pairs (12 messages), plus the new question.
5. The Gemini REST API returns an explanation. The API key stays in an HTTP header between Flask and Google. The student name is not sent as an explicit prompt field.
6. A transaction stores both the question and assistant response, updates the conversation title/time and version, and returns the authoritative message history.
7. The frontend displays the response as text. If generation fails, no partial turn is stored and the unsent question stays in the input for retry.

### Database schema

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

The backend automatically creates tables at startup. All timestamps are stored as UTC ISO-8601 strings, then displayed using the browser's local time. The version field helps prevent concurrent responses from corrupting message order. PostgreSQL tables have row-level security enabled without public policies; the server connects using its direct database role.

### API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Serve the frontend |
| GET | /api/health | App status and provider mode (never returns a key) |
| GET | /api/conversations | List conversations belonging to this browser |
| POST | /api/conversations | Create a conversation with name and grade |
| GET | /api/conversations/<conversation_id> | Retrieve student, metadata and messages |
| POST | /api/conversations/<conversation_id>/messages | Validate question, generate answer, store both messages |

Example conversation creation request:

```json
{"name": "Anjali", "grade": 2}
```

Example message request:

```json
{"question": "Explain gravity."}
```

HTTP status codes: 201 created; 400 invalid input; 403 rejected cross-site request; 404 not found/not owned; 409 concurrent update; 415 JSON required; 422 blocked question; 429 rate/quota limit; 502 upstream error; 503 provider configuration error.

## 6. Deployment — GitHub + Render + Supabase PostgreSQL

A hosted persistent database matters: a free Render web service's local filesystem is ephemeral and can lose files on shutdown/redeploy. **Do not use local SQLite on the hosted submission.** This application requires DATABASE_URL and APP_SECRET when secure production cookies are enabled.

### A. Push to GitHub

Create a new empty repository in your own GitHub account (for example, brightpath-learning-assistant). Run these commands in the extracted project folder:

```bash
git init
git add .
git commit -m "Build BrightPath student learning assistant"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/brightpath-learning-assistant.git
git push -u origin main
```

Check that .env, data/, .venv/ and secret values have not been committed. The project includes .gitignore. If you upload files using GitHub's website, leave out anything excluded by that file and be sure to include the hidden configuration files.

### B. Create the persistent database (Supabase)

1. Go to https://supabase.com/dashboard, sign in and create a new project. Save its database password privately.
2. In that project's **Connect** panel, select the **Session pooler** PostgreSQL connection string (port 5432), which is compatible with IPv4-only networks.
3. Replace the password placeholder with the real database password. Percent-encode URL-reserved password characters. Append `?sslmode=require` (or `&sslmode=require` when the URL already has a query). For stricter certificate validation, use SSL verification with the provider's CA settings. Keep the entire connection string private.
4. No manual table creation is necessary; Flask creates the three tables. Use a dedicated new project/database for this assignment, not an existing unrelated production database.

### C. Deploy to Render

**Option 1: use the Blueprint.** Sign in to https://dashboard.render.com, create a new Blueprint and select your GitHub repository. The included render.yaml defines the web service and configuration. Enter the Gemini key and PostgreSQL URL when prompted. APP_SECRET is generated by Render.

**Option 2: create a Web Service manually.**

1. Go to Dashboard → New → Web Service. Connect your GitHub account and select the repository.
2. Use these values:

| Setting | Value |
|---|---|
| Runtime | Python |
| Branch | main |
| Root directory | leave blank (if repository root contains app.py) |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app` |
| Health check path | `/api/health` |

3. Add environment variables under the service Environment settings:

| Key | Value |
|---|---|
| AI_MODE | gemini |
| GEMINI_API_KEY | your actual Gemini API key |
| GEMINI_MODEL | optional supported model ID; omit for auto-discovery |
| DATABASE_URL | your private Supabase PostgreSQL connection URL |
| APP_SECRET | long random secret; generate below and keep unchanged |
| COOKIE_SECURE | true |

Generate APP_SECRET on your computer:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

4. Deploy and wait for the build and startup logs to finish. Open the actual HTTPS URL provided by Render. The first request after a free-service idle period may take time.
5. Test the full live app: name/grade, Grade 2 gravity, follow-up, new Grade 8 gravity, reload and revisit Grade 2 history. Try an arbitrary new educational question as well. Confirm the database has student, conversation and message rows. Do not show private credentials.
6. Copy the actual repository URL and deployed URL into SUBMISSION.md. Record the demo once the app is deployed and real Gemini calls succeed.

The service, database and AI provider are external accounts. Plan availability, API quota and network access must be verified by the applicant.

### D. Troubleshooting

| Symptom | Fix |
|---|---|
| Python command not found | Install Python 3.12 and add it to PATH; run `py -3.12 --version`. |
| Port 5000 already in use | Set PORT=5001 in .env, restart and open http://127.0.0.1:5001. |
| Practice mode still shown | Set AI_MODE=gemini in .env or Render and restart/redeploy. |
| Gemini rejects credentials or quota | Verify your API key, model access and quota in AI Studio. Wait or configure an available model. |
| Model unavailable | Set GEMINI_MODEL to an available supported text model. |
| Render can't start | Check build/runtime logs and confirm DATABASE_URL, APP_SECRET, COOKIE_SECURE and Python version. |
| DB connection refused | Check host, port, database password, SSL and session pooler string. |
| History gone after restarting / moving devices | Ensure DATABASE_URL is set in production, APP_SECRET remains unchanged, and use the same browser/host without clearing cookies. |
| API reports failure | Retry; if a request timed out, first reopen the conversation to check whether it completed. |

## 7. Testing

### Unit/API tests (no live key needed)

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

14 tests cover home/health, validation, cross-site request rejection, grade differences, separate conversation contexts, message persistence, session isolation, concurrent turn protection, history after restart, rate limits, provider error responses, model discovery and the Gemini REST payload/authorization contract (mocked).

### Optional browser smoke test (requires Playwright and Chromium)

Run Flask in demo mode in one terminal, then in another:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/browser_smoke.py
```

The script opens isolated browser contexts and verifies desktop and mobile behavior, profile selection, grade-specific examples, follow-ups, loading indicator, error/retry, new conversation, reload and private history. You can set TEST_BASE_URL if your app uses another address. The optional TEST_SCREENSHOT_DIR stores screenshots locally.

### Optional database smoke test

Use only a disposable empty PostgreSQL database. Set TEST_DATABASE_URL in the terminal, then run `python -m tests.postgres_smoke`. This creates sample records and verifies data persists across fresh app instances.

See docs/TEST_REPORT.md for the checks performed while preparing the package. Live API output and hosted behavior still require validation with your own Gemini key and deployed service.

## 8. Project structure

```text
student-learning-assistant/
├── app.py                 Flask app, API, session, validation, security
├── ai_service.py          Gemini and offline practice tutor
├── database.py            Schema and SQLite/PostgreSQL access
├── templates/index.html   Responsive chat markup
├── static/
│   ├── app.js             UI, API fetch, history and loading
│   └── style.css          Layout, responsive styling
├── tests/                 Automated and optional integration checks
├── docs/
│   ├── TEST_REPORT.md
│   ├── DEMO_SCRIPT.md
│   └── INTERVIEW_GUIDE.md
├── requirements.txt
├── render.yaml
├── .python-version
├── .env.example
├── .gitignore
├── run_windows.bat
├── SUBMISSION.md
└── README.md
```

## 9. AI tools, security and limitations

**AI tools used:** ChatGPT assisted with planning, code generation, tests, debugging, deployment instructions and documentation. The applicant must review, run and understand the implementation, and accurately document any subsequent tools and changes. Gemini is the runtime AI provider, not a development-time assistant in this package.

**Security:** no secrets are included; all keys and database credentials remain server-side; messages are rendered as plain text; SQL is parameterized; conversation ownership is checked, rate limits are applied, and session cookies are secure on HTTPS. The grade is taken from the stored profile, not trusted from individual chat messages. The app sends the student question and recent context to Gemini, and students should avoid sharing personal information.

**Prototype scope:** browser-session separation is not real account authentication. History is associated with the browser session, not synced across devices. A browser's cookies expire or can be cleared. The rate limit is in-memory for this single-process demonstration. PostgreSQL and browser isolation are supported; a production student system would additionally need authentication, access controls, deletion/data-retention workflows, abuse controls across processes, child privacy review, and independent safety testing. Prompt instructions and provider safeguards are not a guarantee about AI accuracy or child-safety. The student name is not passed to Gemini as a separate field, but personal information typed into questions would be sent. Only use fictitious demo data.

**Context:** the most recent 12 messages are included in the LLM request; the database retains earlier messages. AI output may be imperfect. No streaming, attachments, multi-device accounts or administrator interface were requested.

**Current deliverable:** the application source, local tests and deployment template are complete. A real upstream Gemini response, live deployment, GitHub repository link and actual screen-recording link have not been generated by this package because those require your external accounts/key and personal demonstration. Do not claim those are completed until you verify and record them.

## 10. Submission

Complete SUBMISSION.md with real links, actual time you spent, your own testing observations and any remaining issues. Follow docs/DEMO_SCRIPT.md for a 3–5 minute recording and docs/INTERVIEW_GUIDE.md to prepare for the interview.

### Reference documentation

- Gemini API: https://ai.google.dev/gemini-api/docs
- Gemini API key setup: https://ai.google.dev/gemini-api/docs/api-key
- Flask: https://flask.palletsprojects.com/
- Render Flask deployment: https://render.com/docs/deploy-flask
- Render free instance constraints: https://render.com/docs/free
- Supabase PostgreSQL connection: https://supabase.com/docs/guides/database/connecting-to-postgres
