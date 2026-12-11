# Task Management CRUD API

A containerized RESTful CRUD API built with **Python 3.13**, **FastAPI**, **Uvicorn**, **PostgreSQL 16**, and **Docker Compose** for persistent task management.

> **FlyRank Internship Program — Backend Track**  
> **Assignment:** W1 / W3 A3 — Containerize Your Stack (continuing from A1 & A2)  
> **Student:** Shiv Bhardwaj  
> **Environment:** Windows PowerShell / Docker Desktop / Google Antigravity IDE

---

## 1. Project Overview

The **Task Management CRUD API** keeps the exact same REST API contract, validation rules, error shapes, and HTTP status codes built in Assignments 1 and 2, while upgrading the storage layer to a containerized **PostgreSQL** server orchestrated alongside the API via **Docker Compose**.

```text
Assignment 1:  Client -> FastAPI Routes -> Python list in memory (lost on restart)
Assignment 2:  Client -> FastAPI Routes -> SQLite file (tasks.db on local disk)
Assignment 3:  Client -> FastAPI Routes -> PostgresTaskRepository -> PostgreSQL container (Docker volume)
```

### Architecture & Storage Swap (Routes Unchanged)
- **Repository Swapped, Routes Unchanged:** All database logic lives inside [`repository.py`](repository.py) (`PostgresTaskRepository`) and [`schema.sql`](schema.sql). The FastAPI routes, Pydantic schemas (`TaskCreate`, `TaskUpdate`, `TaskResponse`, `ErrorResponse`), validation exception handler, and HTTP status codes (`200`, `201`, `204`, `400`, `404`) in [`main.py`](main.py) did **not** change their behavior—proving that storage is an implementation detail behind the repository interface.
- **One-Command Stack:** `docker compose up` starts both the `db` (`postgres:16-alpine`) container and the `api` container together on a shared Docker network.
- **Persistent Docker Volume:** Postgres data is stored in the named Docker volume `taskdata` mounted at `/var/lib/postgresql/data`, so tasks survive `docker compose down` and `docker compose up`.
- **No Hardcoded Credentials:** Connection settings come from `.env` (git-ignored), with [`docker-compose.yml`](docker-compose.yml) reading variables from `.env` and [`.env.example`](.env.example) committed as a template.
- **Parameterized Queries:** Every SQL query in [`repository.py`](repository.py) uses `%s` parameterized placeholders via `psycopg` 3—never string concatenation.
- **Automatic Table Creation & Idempotent Seed:** On startup, `lifespan` calls `repo.init_db()`, which runs `schema.sql` (`CREATE TABLE IF NOT EXISTS tasks ...`) and inserts 3 starter tasks **only when the table is empty**.

---

## 2. Quick Start (One Command)

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with Docker Compose v2)
- Git

### Run on a Clean Clone

1. **Clone the repository and enter the directory:**
   ```powershell
   git clone <your-repo-url>
   cd flyrank-w3-a3
   ```

2. **Create `.env` from `.env.example`:**
   On macOS / Linux / Git Bash:
   ```bash
   cp .env.example .env
   ```
   On Windows PowerShell:
   ```powershell
   Copy-Item .env.example .env
   ```

3. **Start the entire stack (API + PostgreSQL) with one command:**
   ```powershell
   docker compose up --build
   ```
   *(Add `-d` to run in detached background mode: `docker compose up -d --build`.)*

Once healthy, the API is available at:
- **API Base:** `http://127.0.0.1:8000`
- **Tasks Endpoint:** `http://127.0.0.1:8000/tasks`
- **Interactive Swagger UI:** `http://127.0.0.1:8000/docs`

### Stage 0 Standalone Postgres Command (Before Compose)
During Stage 0, PostgreSQL was first started directly in Docker with a persistent volume:
```powershell
docker run --name taskdb -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=tasks -p 5432:5432 -v taskdata:/var/lib/postgresql/data -d postgres:16-alpine
```

---

## 3. Environment Variables (`.env.example`)

All secrets are stored in `.env` (ignored by `.gitignore` and never committed). See [`.env.example`](.env.example) for the required keys:

| Variable | Example Value | Purpose |
|---|---|---|
| `POSTGRES_USER` | `postgres` | PostgreSQL user used by `db` and `api` |
| `POSTGRES_PASSWORD` | `changeme` | PostgreSQL password (required by `docker-compose.yml`) |
| `POSTGRES_DB` | `tasks` | Database name created on Postgres startup |
| `DATABASE_URL` | `postgresql://postgres:changeme@localhost:5432/tasks` | Connection string used when running the API locally outside Docker |

Inside Docker Compose, the `api` container connects to Postgres over the Compose network using the service hostname `db`:
`postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}`.

---

## 4. Database Schema

Defined in [`schema.sql`](schema.sql):

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE
);
```

On first run, if `SELECT COUNT(*) FROM tasks` is `0`, `PostgresTaskRepository.init_db()` seeds:
1. `Learn Python` (`done = false`)
2. `Learn FastAPI` (`done = false`)
3. `Build CRUD API` (`done = true`)

---

## 5. Project Structure

```text
flyrank-w3-a3/
│
├── main.py                  # FastAPI app, schemas, validation, routes (storage-agnostic)
├── repository.py            # PostgresTaskRepository using psycopg 3 + parameterized SQL
├── schema.sql               # DDL for tasks table
├── Dockerfile               # Container image recipe for FastAPI app (python:3.13-slim)
├── docker-compose.yml       # Orchestrates api + db (postgres:16-alpine) + taskdata volume
├── .dockerignore            # Excludes .venv, .git, .env, local files from Docker build context
├── .env.example             # Committed template of required environment variables
├── .env                     # Local secrets (git-ignored)
├── .gitignore               # Ignores .env, .venv/, __pycache__/, *.pyc, tasks.db*
├── requirements.txt         # FastAPI, Uvicorn, Pydantic, psycopg[binary], python-dotenv
├── README.md                # Documentation and verification logs
└── docs/
    ├── postgres-psql.png    # Live psql \dt and SELECT * FROM tasks output screenshot
    ├── db-browser.png       # A2 SQLite DB Browser screenshot
    ├── swagger-ui.png       # Swagger UI screenshot
    └── stage4_queries.sql   # A2 SQLite exploration queries
```

---

## 6. API Endpoints Reference

| Method | Endpoint | Repository / SQL Operation | Success Status | Error Status |
|---|---|---|---|---|
| `GET` | `/` | — (API metadata) | `200 OK` | — |
| `GET` | `/health` | — (Health check) | `200 OK` | — |
| `GET` | `/tasks` | `SELECT id, title, done FROM tasks ORDER BY id` | `200 OK` | — |
| `GET` | `/tasks/{id}` | `SELECT id, title, done FROM tasks WHERE id = %s` | `200 OK` | `404 Not Found` |
| `POST` | `/tasks` | `INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING ...` | `201 Created` | `400 Bad Request` |
| `PUT` | `/tasks/{id}` | `UPDATE tasks SET title = %s, done = %s WHERE id = %s RETURNING ...` | `200 OK` | `400 Bad Request`, `404 Not Found` |
| `DELETE` | `/tasks/{id}` | `DELETE FROM tasks WHERE id = %s` | `204 No Content` | `404 Not Found` |

---

## 7. Proving Persistence Across App + Container Restarts

To verify that rows survive stopping and removing both the `api` and `db` containers:

1. Started the full stack cleanly with `docker compose up -d --build` (3 seeded tasks present).
2. Created a new task via `POST /tasks` (`id: 4`, `"Prove Docker Persistence"`) and marked it done via `PUT /tasks/4` (`"done": true`).
3. Executed `docker compose down` — stopping and removing both `flyrank-w3-a3-api-1` and `flyrank-w3-a3-db-1` plus the network (while keeping the `taskdata` volume).
4. Executed `docker compose up -d` to recreate and start fresh containers.
5. Queried `GET /tasks` and `psql` inside `db` — task `4` (`"Prove Docker Persistence"`, `"done": true`) was still present.

### Verified `curl -i` Output (Docker Compose Stack)

```powershell
# 1. Create a task (201 Created)
PS> curl.exe -i -s -X POST http://127.0.0.1:8000/tasks -H "Content-Type: application/json" -d '{\"title\": \"Prove Docker Persistence\"}'
HTTP/1.1 201 Created
date: Fri, 11 Dec 2026 11:54:24 GMT
server: uvicorn
content-length: 56
content-type: application/json

{"id":4,"title":"Prove Docker Persistence","done":false}

# 2. Update the task (200 OK)
PS> curl.exe -i -s -X PUT http://127.0.0.1:8000/tasks/4 -H "Content-Type: application/json" -d '{\"done\": true}'
HTTP/1.1 200 OK
date: Fri, 11 Dec 2026 11:54:24 GMT
server: uvicorn
content-length: 55
content-type: application/json

{"id":4,"title":"Prove Docker Persistence","done":true}

# 3. Tear down and recreate all containers
PS> docker compose down
PS> docker compose up -d

# 4. Verify tasks survived the full-stack restart (200 OK)
PS> curl.exe -i -s http://127.0.0.1:8000/tasks
HTTP/1.1 200 OK
date: Fri, 11 Dec 2026 11:54:35 GMT
server: uvicorn
content-length: 194
content-type: application/json

[{"id":1,"title":"Learn Python","done":false},{"id":2,"title":"Learn FastAPI","done":false},{"id":3,"title":"Build CRUD API","done":true},{"id":4,"title":"Prove Docker Persistence","done":true}]
```

### PostgreSQL Verification Screenshot (`psql \dt` + `SELECT`)

![PostgreSQL psql Verification](docs/postgres-psql.png)

---

## 8. Git Commit Progression (A1 -> A2 -> A3)

### Assignment 1 (In-Memory CRUD API)
- `2937a4c` — `Stage 0: hello server`
- `5be1f98` — `Stage 1: root and health endpoints`
- `ea9c497` — `Stage 2: read endpoints with 404`
- `4cd8dbd` — `Stage 3: create with validation`
- `45202ed` — `Stage 4: full CRUD`
- `982062c` — `Stage 5: Swagger UI`
- `28b1848` — `Stage 6: publish and docs`

### Assignment 2 (SQLite Persistence)
- `ffbeb51` — `Stage 0: create SQLite database`
- `65697f1` — `Stage 1: database read endpoints`
- `b76c190` — `Stage 2: insert into database`
- `da3bb4e` — `Stage 3: update and delete with SQL`
- `0e2e2d3` — `Stage 4: explored SQLite`
- `5a611ae` — `Stage 5: database documentation`
- `24171f1` — `Stage 5: add DB Browser screenshot`

### Assignment 3 (Containerized PostgreSQL & Docker Compose)
- `8c41233` — `Stage 0: Postgres in Docker + gitignore`
- `5fffa44` — `Stage 1: connect via .env and create table`
- `c619af5` — `Stage 2: read from Postgres`
- `7fcd10c` — `Stage 3: full CRUD on Postgres`
- `28284ef` — `Stage 4: docker-compose the whole stack`
- `Stage 5: one-command stack + docs` — Updated `README.md`, added `docs/postgres-psql.png`, and verified `.env.example` round-trip

---

## 9. Attribution

Developed by **Shiv Bhardwaj** as part of the **FlyRank Backend Internship Program (Assignment A3 — Containerize Your Stack)**.
