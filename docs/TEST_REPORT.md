# Verification report

Date: 25 December 2026

The following checks were performed during AI-assisted package preparation, using Python 3.12, Flask, local SQLite, a disposable PostgreSQL server and headless Chromium. The included project source and tests do not contain production credentials.

| Check | Result |
|---|---|
| Python unit/API suite | PASS — 14 tests |
| Python compilation | PASS |
| JavaScript syntax | PASS |
| Local server startup and health | PASS |
| Production-style Gunicorn startup with PostgreSQL and secure cookie flags | PASS — local loopback, test configuration only |
| Student profile validation and grades 1–12 | PASS |
| Grade 2 / Grade 8 offline comparison | PASS — scripted practice responses, not live AI |
| Chat history and persistence after app reload / restart | PASS |
| Context sent to Gemini request payload | PASS — provider request mocked |
| Gemini model discovery and API-key header | PASS — provider request mocked |
| Loading animation and simulated API error/retry | PASS — browser UI |
| New conversation and previous conversation switching | PASS — browser UI |
| Responsive desktop (1440×900) / mobile (390×844) | PASS — inspected browser rendering |
| Isolation between browser sessions | PASS |
| SQLite transactions / optimistic concurrency | PASS |
| Local PostgreSQL schema, writes, reads and restart persistence | PASS — actual disposable PostgreSQL |
| Real Gemini response quality | NOT RUN — applicant must supply a valid API key and run the live check |
| Actual cloud deployment and Supabase connection | NOT RUN — applicant must configure external account, credentials and verify hosted service |
| GitHub link and screen recording | NOT CREATED — applicant must upload the project and record their real live demo |

## Debugging during package preparation

- The system Chromium executable was unavailable and its usual browser download was blocked. An alternative locally installed headless Chromium was used, and the browser test then passed.
- The temporary PostgreSQL helper initially failed because Unix-domain sockets were unavailable in the test environment. PostgreSQL was instead started over loopback TCP, and the database smoke test passed.
- The project was tested again after enabling PostgreSQL row-level security, adjusting the offline follow-up response, and refining the mobile/desktop UI.

Time note: the supplied package was produced and locally verified in an approximately 13-minute AI-assisted coding session (observed environment work, excluding the applicant’s own tasks). The applicant must separately log their actual code review, configuration, testing, deployment and recording time. Do not present an invented 3–4 hour total or imply that live AI or deployment was tested before it is verified.
