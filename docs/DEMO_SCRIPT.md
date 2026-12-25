# 3–5 minute screen-recording guide

Record your actual deployed application in **Gemini enabled** mode. Do not present the offline practice examples as real AI. Use a fictional or first-name-only student and never show .env, API keys or database passwords.

| Time | Demonstration | Suggested narration |
|---|---|---|
| 0:00–0:25 | Open your deployed URL. Introduce BrightPath. | "BrightPath is an AI-powered learning assistant for school students. It adapts explanations to the selected grade." |
| 0:25–1:00 | Enter a student name, select Grade 2, create a conversation. Ask "Explain gravity." | "The backend retrieves this student's grade and sends grade-specific instructions to Gemini. Younger students get short, familiar explanations." |
| 1:00–1:35 | Ask "Can you give me another example?" Show the loading and reply. | "The previous question and response are stored and passed to the AI as context." |
| 1:35–2:05 | Change to Grade 8, start a new conversation, ask the identical gravity question. | "This is a different conversation. The explanation now uses more scientific vocabulary. The earlier context does not leak across conversations." |
| 2:05–2:35 | Open the Grade 2 conversation from the sidebar; refresh the page. | "Conversation history, student details, messages and timestamps are stored in the database. Data is available after refreshing." |
| 2:35–3:20 | Briefly open safe source files and describe the architecture. | "Flask provides REST endpoints, database.py handles storage, and ai_service.py sends requests to Gemini. API credentials stay in environment variables." |
| 3:20–3:45 | Explain deployment and tests; mention limits. | "The deployment uses Render and persistent PostgreSQL. I tested validation, persistence and browser behavior. The prototype uses browser-session ownership and has bounded AI context." |
| 3:45–4:00 | Summarize and close. | "The goal is understanding, not just getting answers. The assistant explains concepts and encourages students to think." |

## Recording checklist

1. Test the deployed link and Gemini before recording so an API quota error does not interrupt the demonstration.
2. Use Windows Snipping Tool screen recording or Xbox Game Bar, OBS, Loom or another tool you have.
3. Aim for about four minutes. Show a real response and a different real response for another grade.
4. Never show secrets in a terminal, browser dev tools, Render settings, Supabase connection panel or AI Studio.
5. Upload the recording to a service the recruiter can access and test the sharing link in a private window.
6. State actual limitations and time spent. Review the code and answer questions in your own words.
