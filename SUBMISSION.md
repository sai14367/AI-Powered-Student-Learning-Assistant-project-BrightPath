# Assignment submission — AI-Powered Student Learning Assistant

**Applicant:** Potha Anjali

> Complete the bracketed fields only after you have performed the corresponding steps. Do not invent links, actual time or test results.

## Submission links

- GitHub repository: [paste actual public/reviewer-accessible repository URL]
- Deployed application: [paste actual HTTPS Render URL]
- 3–5 minute demonstration: [paste accessible recording URL]

## Project overview

BrightPath is a responsive web application in which students select their name and grade, ask learning questions and receive age-appropriate tutoring explanations. It uses Flask, HTML/CSS/JavaScript, SQLite for local development, PostgreSQL for cloud persistence and the Gemini API for live AI responses.

## AI tools used

ChatGPT assisted with the project design, implementation, documentation, tests and debugging. The Gemini API powers the application at runtime.

Additional tools I personally used: [list any additional tools, if applicable].

## Actual time spent

- AI-assisted source generation and local verification: approximately 13 minutes (AI-assisted package preparation; see docs/TEST_REPORT.md).
- My setup and code review: [actual time]
- My AI testing, troubleshooting and deployment: [actual time]
- My demonstration and submission: [actual time]
- **Total actual time:** [sum of actual time, not an estimate presented as fact]

## Technical challenges and resolutions

These are the engineering challenges addressed in the supplied implementation; review the code and describe your own observations before submitting.

1. Grade-appropriate explanations: a grade-specific system instruction guides vocabulary, depth, examples and follow-up questions.
2. Conversation memory: the server retrieves recent stored turns and includes their roles and content in each Gemini request.
3. Secure third-party integration: secrets are read from environment variables and used only in backend requests.
4. Database persistence on Render: the local SQLite option is replaced with a persistent PostgreSQL database URL in production.
5. Failed AI calls and overlapping requests: user-friendly errors, preserved draft text, atomic message inserts and version checks protect the chat history.

Challenges I personally encountered / how I resolved them: [record real setup, deployment or testing issues].

## Incomplete features or limitations

- Before the user configures the live API key and cloud database, the app is in offline practice mode or shows a provider configuration error; real AI calls and hosted persistence need final validation.
- Browser sessions separate history, but cross-device user accounts and production-scale child safety controls are not included in this prototype.
- [Update after your live demo, and disclose any requirements you could not verify.]

## Verification before submitting

- [ ] Real Gemini mode answers a Grade 2 gravity question.
- [ ] New Grade 8 conversation produces a more advanced explanation.
- [ ] A follow-up uses conversation context.
- [ ] Previous messages are retrievable after refreshing the deployed page.
- [ ] Invalid input and AI errors are handled clearly.
- [ ] Supabase PostgreSQL contains the expected stored rows.
- [ ] GitHub contains no .env or private key.
- [ ] Deployed URL is accessible without local setup.
- [ ] Recording lasts 3–5 minutes and reviewer access works.
- [ ] Actual time and personal troubleshooting are documented truthfully.
