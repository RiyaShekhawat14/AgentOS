# AgentOS

**An AI operations platform where you build an agent, choose what it is allowed to do, give it a task, and watch it plan, work and answer. Risky actions wait for your approval.**

## Live demo

| | Link |
| --- | --- |
| Website | https://agent-os-kappa-green.vercel.app |
| API | https://agentos-backend-t616.onrender.com |
| API docs (try every endpoint) | https://agentos-backend-t616.onrender.com/docs |

- Register a new account, or log in as the demo user `demo@agentos.dev` / `demo123`. The demo account is public, so do not store anything private in it.
- The demo runs on free hosting. If nobody has used it for about 15 minutes the server is asleep, and the first request can take up to a minute. Wait and retry.
- The `code` and `test_runner` tools are switched off on the public demo, because they run Python on the server.

Built by **Riya Shekhawat** and **Khushi Akhar** (B.E. AI & Data Science, MBM University) as a minor project.

## What it does

1. You **create an agent**: a name, instructions, and the tools it may use.
2. You give it a **task**, for example "Find the average order value in my sales CSV".
3. The agent loads its instructions, its memory and the most relevant parts of your documents.
4. It writes a short plan, then repeats: **choose a tool, check the permission, run it, read the result**.
5. Every tool has a permission: `auto` (runs now), `ask` (waits for you to **Approve** or **Reject**) or `blocked` (never runs).
6. If it used tools, it **checks its own answer** once against the task and the tool results, and fixes it if something is wrong or missing.
7. It gives a final answer and saves a short memory of the run.

You watch every step live, and you can stop a run at any time. Each run is limited to 8 tool calls and 300 seconds (time spent waiting for you is not counted).

## Features

| Feature | What you get |
| --- | --- |
| **Agent builder** | Create, edit and delete agents. Pick tools and a permission for each one. |
| **Live run monitor** | A step graph that updates as the agent works, with Approve and Reject buttons and the final result. |
| **Human approval** | Risky tools pause the run until a person decides. |
| **Knowledge base (RAG)** | Upload PDF, TXT, CSV or MD files (up to 10 MB). The agent searches them by meaning. |
| **Memory** | Short-term notes about recent runs and long-term facts per agent, with a viewer page. |
| **Scheduler** | Recurring runs from a cron schedule, which survive a restart. |
| **Dashboard** | Cards and charts for runs, success rate and tool use. |
| **Audit log and alerts** | A timeline of what happened in every run, with alerts for failures and approvals. |
| **Resume tailor** | Match a resume with a job description, then improve **your own resume** for that job: the same sections, order and lines, with a summary and a few lines made stronger for the job. Shows every change (before and after) and downloads an ATS-friendly PDF (one column, plain text, standard headings) or a .docx. An edit that adds a skill, number or claim your resume does not have is refused and the original line stays. |
| **Interview coach** | Practice questions by topic or written for a job description, one at a time, with a score out of 10, missed points, a sample answer and a session summary. |
| **Chat** | Talk to an agent in a conversation. Each message is a normal run (tools, approvals, limits), sent with the last few turns as context. Shows each tool step live, lets you approve a step right in the chat, and attach a file (📎) for the agent's tools. |
| **Multi-agent teams** | An agent with the `ask_agent` tool (for example the Team Lead template) can give part of a task to your other agents. Each helper works in its own run with its own tools and approvals, and its steps show in the chat. A helper cannot ask a third agent, and stopping the lead stops its helper. |
| **Self-check** | Before a final answer that used tools goes out, the agent checks it against the task and the tool results and gets one chance to fix it. Shown as a Self-check step. Turn off with `AGENT_VERIFY=0`. |
| **Agent templates** | Ready-made agents (Placement Coach, Marketing Agent, Code Helper, Research Assistant, Team Lead) that fill the New agent form with instructions and the right tools. Tools turned off on the server are greyed out. |
| **Marketing emails** | Mailing lists (only people who agreed), and an agent on a schedule writes the email every day. It waits in the Outbox until you approve, edit or reject it. Every email has an unsubscribe link. |
| **Login and safety limits** | JWT login, bcrypt passwords, logout that revokes the token, login attempt limits, run caps. |

## Tools the agent can use

| Tool | What it does | Default permission |
| --- | --- | --- |
| `web_search` | Searches the internet (DuckDuckGo) and returns title, link and snippet | auto |
| `calculator` | Safe maths: arithmetic, percentages, mean, min, max | auto |
| `csv_reader` | Reads a CSV uploaded to the agent: columns, sample rows, totals by group, outliers | auto |
| `code` | Runs a short Python script (10 second and 256 MB limit) | ask |

Career tools (resume, interview prep, coding practice):

| Tool | What it does | Default permission |
| --- | --- | --- |
| `resume_parser` | Reads an uploaded resume (PDF, DOCX, TXT, MD): contact details, links, sections, skills, missing sections | auto |
| `jd_matcher` | Compares a resume with a job description: match score, matched and missing skills, tips | auto |
| `resume_export` | Saves a tailored resume as a Word file in the agent's files | ask |
| `question_bank` | Interview questions with key points (DSA, DBMS, OS, networks, OOP, Python, SQL, ML, system design, web, HR) | auto |
| `answer_scorer` | Scores an answer out of 10: key points, STAR or example, clarity; lists what was missed | auto |
| `web_fetch` | Reads one public web page (job post, company page). Local and private addresses are refused | auto |
| `test_runner` | Runs a coding solution against test cases in the code sandbox. Off when `DISABLE_CODE_TOOL=1` | ask |
| `code_linter` | Finds syntax errors, likely bugs and style issues in Python without running it | auto |
| `github_reader` | Reads a public GitHub repository: description, files, README or one file | auto |
| `queue_email` | Writes a marketing email for a mailing list into the Outbox. Nothing is sent until you approve it on the Marketing page | auto |

Documents, files and teamwork:

| Tool | What it does | Default permission |
| --- | --- | --- |
| `document_reader` | Reads an uploaded PDF, Word, text or Markdown file so the agent can summarise it | auto |
| `pdf_export` | Saves a summary or report as a PDF in the agent's files | ask |
| `code_file` | Saves code as a file to download (.py, .js, .java, .sql...). It is never run | ask |
| `ask_agent` | Gives part of the task to another of your agents and returns its answer. The helper still asks before its own risky tools | auto |

Upload resumes, job descriptions and notes on the agent page (Files: .csv, .pdf, .docx, .txt, .md and code files, up to 5 MB).
Scores from `jd_matcher` and `answer_scorer` are guides for practice, not results of a real hiring system.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, Recharts |
| Backend | FastAPI, SQLAlchemy, APScheduler |
| Agent loop | LangGraph |
| Language model | Groq API (default `openai/gpt-oss-120b`, falls back to `openai/gpt-oss-20b` when busy) |
| Embeddings | `all-MiniLM-L6-v2` (384 dimensions) through fastembed |
| Database | PostgreSQL with pgvector |
| Cache and limits | Redis (optional, falls back to memory) |
| Infrastructure | Docker, GitHub Actions CI |
| Hosting (demo) | Vercel (frontend), Render (backend), Neon (database) |

## Architecture

```
User in browser
      |
Next.js frontend  --(REST calls with login token, live steps by SSE)-->  FastAPI backend
                                                                              |
        +---------------------------+------------------+----------------------+
        |                           |                  |                      |
 PostgreSQL + pgvector      Run engine (LangGraph)   Scheduler          Auth, metrics, audit
 (users, agents, runs,             |                (starts runs
  steps, documents,                +--> Groq API     on a schedule)
  embeddings, memories)            +--> Tools: web search, calculator, CSV reader, code
                                   +--> Knowledge base (search by meaning)
                                   +--> Memory (short and long term)
```

More detail is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Run it on your computer

You need Python 3.10+, Node 20+, Docker, and a free [Groq API key](https://console.groq.com/keys).

```bash
# 1. settings
cp .env.example .env            # on Windows PowerShell: copy .env.example .env
# open .env and set GROQ_API_KEY and JWT_SECRET

# 2. database and redis
docker compose -f infra/docker-compose.yml up -d

# 3. backend (run from the project root)
cd backend && python -m venv venv && venv\Scripts\activate && pip install -r requirements.txt && cd ..
python -m contracts.seed        # creates the tables and demo data (safe to repeat)
uvicorn backend.main:app --reload

# 4. frontend (a second terminal)
cd frontend && npm install && npm run dev
```

- App: http://localhost:3000
- API docs: http://localhost:8000/docs
- Check the model is ready: `GET /llm/status` in the API docs.

Make a secret for `JWT_SECRET` with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Everything in Docker

```bash
docker compose --env-file .env -f infra/docker-compose.yml --profile full up --build -d
```

This starts Postgres, Redis, the backend (http://localhost:8000) and the frontend (http://localhost:3000).

## Deploy it for free

This is how the live demo is hosted. All four services have a free plan, but plans change, so check each pricing page.

| Part | Service | Key settings |
| --- | --- | --- |
| Language model | [Groq](https://console.groq.com) | Create an API key |
| Database | [Neon](https://neon.tech) | Create a project, copy the connection string |
| Backend | [Render](https://render.com) (Docker) | Dockerfile path `./infra/backend.Dockerfile`, build context `.`, health check `/health` |
| Frontend | [Vercel](https://vercel.com) | Root directory `frontend` |

**Render environment variables**

| Name | Value |
| --- | --- |
| `DATABASE_URL` | The Neon connection string |
| `JWT_SECRET` | A long random secret (32+ characters) |
| `GROQ_API_KEY` | Your Groq key |
| `DISABLE_CODE_TOOL` | `1` (recommended on a public server) |
| `CORS_ORIGINS` | Your Vercel address, with no trailing slash |

**Vercel environment variable**

| Name | Value |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Your Render address, with no trailing slash and no `/api` |

Deploy in this order: Groq, Neon, Render, Vercel, then add `CORS_ORIGINS` on Render. Because `NEXT_PUBLIC_API_URL` is read when the frontend is built, redeploy the frontend after changing it.

**Limits of the free plans**

- Render sleeps after about 15 minutes without traffic. The scheduler does not fire while it sleeps.
- Files saved on Render's free disk, such as uploaded CSVs, are lost on restart. Knowledge-base documents are safe because they live in the database.
- Groq's free plan has daily and per-minute limits. If the main model reaches its limit, the agent tries `GROQ_FALLBACK_MODEL` once (Groq counts limits per model). If both are busy, wait a minute.

More in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Settings (`.env`)

| Name | Meaning | Default |
| --- | --- | --- |
| `DATABASE_URL` | Postgres connection | the Docker database |
| `REDIS_URL` | Redis connection (optional) | local Redis |
| `JWT_SECRET` | Secret for login tokens, at least 32 characters. If missing, a random one is used and everyone is logged out on restart | random |
| `JWT_EXPIRE_HOURS` | How long a login lasts | `24` |
| `GROQ_API_KEY` | Your Groq API key (required) | empty |
| `GROQ_MODEL` | Model the agents use | `openai/gpt-oss-120b` |
| `GROQ_FALLBACK_MODEL` | Model tried once when the main one is busy or Groq has a server problem (empty = off) | `openai/gpt-oss-20b` |
| `CORS_ORIGINS` | Website addresses allowed to call the API directly (comma separated) | empty |
| `DISABLE_CODE_TOOL` | Set to `1` to turn off the `code` and `test_runner` tools on a public server | off |
| `DB_CONNECT_TIMEOUT` | Seconds to wait for the database (free databases need time to wake up) | `15` |
| `GITHUB_TOKEN` | Optional token for `github_reader` (higher request limit) | empty |
| `EMAIL_PROVIDER` | How marketing emails are sent: `brevo` (HTTPS API, works on Render free) or `smtp` | empty (sending off) |
| `BREVO_API_KEY` | Brevo API key, when `EMAIL_PROVIDER=brevo` | empty |
| `EMAIL_FROM` / `EMAIL_FROM_NAME` | Sender address (verified with your provider) and name | empty |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_STARTTLS` | SMTP server, when `EMAIL_PROVIDER=smtp` (port 465 uses SSL). Render's free plan blocks SMTP ports | – / `587` / – / – / `1` |
| `PUBLIC_API_URL` | Public address of this API, used in unsubscribe links | `http://localhost:8000` |
| `AGENT_MAX_STEPS` | Tool calls allowed per run | `8` |
| `AGENT_VERIFY` | Self-check of answers that used tools (`0` turns it off) | `1` |
| `AGENT_RUN_TIMEOUT` | Seconds allowed per run | `300` |
| `MAX_PARALLEL_MODEL_CALLS` | Model calls at the same time (runs waiting for you do not count) | `2` |
| `MAX_ACTIVE_RUNS_PER_USER` / `MAX_ACTIVE_RUNS` | Runs in progress per user / in total before new ones get "try again" | `3` / `20` |
| `LOGIN_MAX_FAILS_PER_EMAIL` / `LOGIN_MAX_FAILS_PER_IP` / `LOGIN_FAIL_WINDOW_SECONDS` | Wrong passwords allowed in the window before login is paused | `5` / `20` / `900` |
| `STORAGE_DIR` | Folder for files uploaded to agents | `backend/storage` |
| `BACKEND_URL` | Where the frontend forwards `/api` calls (set when building the frontend) | `http://localhost:8000` |
| `NEXT_PUBLIC_API_URL` | Call a backend on another address directly (used on Vercel) | `/api` |

## API at a glance

All endpoints except register, login and `/health` need a login token. Each user only sees their own data. The full list is in [`docs/API.md`](docs/API.md) and on the live `/docs` page.

| Endpoint | Purpose |
| --- | --- |
| `POST /auth/register`, `POST /auth/login` | Create an account, get a token |
| `POST /auth/logout` | End this login on the server (the token stops working) |
| `GET/POST /agents`, `GET/PUT/DELETE /agents/{id}` | Agent builder |
| `GET/POST /agents/{id}/files`, `GET/DELETE /agents/{id}/files/{name}` | Agent files (CSV, resumes, job descriptions, notes): list, upload, download, delete |
| `POST /agents/{id}/runs` | Start a run with `{ "task": "..." }` |
| `GET /runs`, `GET /runs/{id}` | List runs, see steps and result |
| `GET /runs/{id}/stream` | Live updates (Server-Sent Events) |
| `GET /runs/{id}/approvals` | Steps waiting for your approval |
| `POST /runs/{id}/steps/{step_id}/approve` or `/reject` | Answer an approval |
| `POST /runs/{id}/stop` | Stop a run |
| `GET /llm/status` | Is the model ready? |
| `GET/POST /agents/{id}/knowledge`, `DELETE /agents/{id}/knowledge/{doc_id}`, `GET /agents/{id}/knowledge/search` | Documents the agent can read (RAG) |
| `GET/POST /agents/{id}/memory`, `DELETE /memory/{id}` | Agent memory |
| `GET /metrics` | Numbers for the dashboard |
| `GET/POST /schedules`, `PATCH/DELETE /schedules/{id}`, `POST /schedules/{id}/run-now` | Recurring runs |
| `POST /career/resume/analyze`, `POST /career/resume/tailor` | Resume match score, and a resume rewritten for a job (form data: `file` or `resume_text`, and `jd_text`) |
| `GET /career/interview/topics`, `POST /career/interview/questions`, `POST /career/interview/answer` | Interview coach: questions by topic or from a job description, and a scored answer with a sample answer |
| `GET/POST /chats`, `GET/DELETE /chats/{id}`, `POST /chats/{id}/messages` | Chat with an agent (each message starts a run) |
| `GET /agent-templates` | Ready-made agents and the tools turned off on this server |
| `GET /marketing/status`, `GET /marketing/lists`, `GET/POST /marketing/contacts`, `POST /marketing/contacts/import`, `DELETE /marketing/contacts/{id}` | Email set-up and mailing lists |
| `GET /marketing/outbox`, `PATCH /marketing/outbox/{id}`, `POST /marketing/outbox/{id}/approve`, `POST /marketing/outbox/{id}/reject` | Emails written by agents: edit, approve (send) or reject |
| `GET/POST /unsubscribe/{token}` | Public unsubscribe link in every email (no login) |

## Security

- Passwords are stored as bcrypt hashes, never as text.
- Login gives a signed token (JWT). Logout revokes it on the server.
- Every agent, run, document, memory and schedule is checked against the logged-in user. Someone else's data answers `404`.
- Repeated wrong passwords pause login for that email and address.
- Uploads are limited to known file types and 10 MB.
- The `code` tool asks for approval by default, runs in an empty temporary folder with time and memory limits, and can be disabled with `DISABLE_CODE_TOOL=1`.
- Secrets live in `.env` or in the hosting dashboard. `.env` is never committed.

## Tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest backend/tests
```

108 backend tests. They use an in-memory database and a fake model, so they need no Docker and no Groq key. GitHub Actions runs them, plus the frontend lint, type check and build, on every push and pull request.

## Folders

```
backend/   agents, tools, approval, engine (LangGraph), runs, auth, rag, memory, metrics, scheduler, audit, tests
frontend/  Next.js app (agents, runs, dashboard, knowledge, memory, schedule, audit)
contracts/ seed data shared by both of us
infra/     docker-compose (Postgres + pgvector, Redis, optional backend and frontend) and Dockerfiles
docs/      architecture, API reference, deployment guide
```

## Team

| Area | Owner |
| --- | --- |
| Agent builder, tools, approval, run engine, live run monitor | Riya Shekhawat |
| Login and app shell, knowledge base, memory, dashboard, scheduler, Docker, CI, docs | Khushi Akhar |
| Database tables and seed data | Shared |

Working rules: each person edits only their own folders, tell the other person before changing `backend/db/models.py`, and work on a branch that is merged by pull request.