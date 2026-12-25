# Interview preparation — BrightPath

This guide explains the implementation; do not memorize without running and inspecting the code.

## 60-second explanation

BrightPath is a web-based AI learning assistant. A student selects a first name and grade, creates a conversation and asks a question. Flask validates the student's request and retrieves their grade and recent chat history from the database. It creates an age-specific system prompt and calls the Gemini API without exposing the key to the browser. The assistant returns an explanation with examples and learning prompts. The backend stores the message pair and timestamps transactionally, while the frontend updates the conversation and history list. SQLite makes testing easy; PostgreSQL supports persistent cloud deployment on Render.

## Questions you may be asked

**Why Flask instead of React + Node?**  
The assignment allows any stack. Flask serves the HTML and REST API from one service, lowering setup complexity. Vanilla JavaScript handles dynamic chat without a separate build step. A larger project could replace the frontend with React without changing the API contract.

**What is REST here?**  
The frontend calls GET endpoints to retrieve existing chats and POST endpoints to create chats and messages. Requests and responses use JSON.

**How is the UI connected to the backend?**  
Look in static/app.js at the api() function and chat form submission handler. Fetch sends JSON to Flask; success updates DOM text and failures display an error.

**How are different grades handled?**  
The conversation stores a reference to a student profile. The backend loads the grade and grade_guidance() returns language requirements appropriate to it. Changing the grade creates a new conversation, so its context is separate.

**How does AI remember context?**  
build_payload() includes the last 12 messages in alternating user/model roles plus the new question. The whole history remains in the database even though AI context is bounded.

**Why limit context?**  
It reduces token usage, latency and context size. It is a conscious tradeoff because older turns may be forgotten by the model. A future version could summarize older turns.

**What is a primary key and foreign key in this design?**  
Students, conversations and messages have UUID primary keys. conversations.student_id references students.id, and messages.conversation_id references conversations.id.

**Can different students access one another's data?**  
The server checks a signed browser-session owner ID on each conversation operation. Different browsers get separate history. This is not full multi-device authentication or authorization suitable for real student accounts.

**How do you handle concurrency?**  
The frontend disables actions while generation runs. The database version condition verifies no other message was committed first. Both messages and metadata are saved in a single transaction, or the update rolls back.

**What happens if Gemini does not answer?**  
AIError maps common failures to safe messages and HTTP codes. No question/assistant pair is committed unless a valid response comes back. The browser retains the draft text so the student can retry.

**How is the API key secured?**  
A local .env or Render environment variable provides the key. It is only sent as x-goog-api-key to the official Gemini API. It is never written to frontend code or logged in API responses. .gitignore excludes .env.

**Why PostgreSQL in production?**  
Free Render disk is ephemeral. A managed PostgreSQL instance persists the three relational tables across app restarts. SQLite and PostgreSQL are supported with the same database layer.

**How did you test the application?**  
The package contains automated API tests, a browser smoke test and a PostgreSQL smoke test. Unit tests mock Gemini's network call to check the correct request structure. Live Gemini output and hosted persistence must be checked separately with your real setup.

**What would you improve with more time?**  
User login, multi-device accounts, delete/export history, production-grade moderation and child-privacy controls, shared rate limiting, observability and context summarization.

## Small code changes to practice

- Change the welcome greeting (templates/index.html or renderConversation in static/app.js).
- Change maximum question length consistently in app.py and templates/index.html.
- Add a different Grade 6 prompt in grade_guidance() (ai_service.py).
- Add one suggested educational question in templates/index.html.
- Explain and adjust MAX_CONTEXT_MESSAGES, keeping the history length even so role pairs are preserved.
- Run the automated tests after each change.
