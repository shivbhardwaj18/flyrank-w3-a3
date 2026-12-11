# Task Management CRUD API

A clean RESTful CRUD API built with **Python 3.10+**, **FastAPI**, **Uvicorn**, and **SQLite (`sqlite3`)** for persistent task management.

> **FlyRank Internship Program — Backend Track**  
> **Assignment:** W3 A2 — Connecting Your CRUD to the Database (continuing from W2 A1)  
> **Student:** Shiv Bhardwaj  
> **Environment:** Windows PowerShell / Google Antigravity IDE

---

## 1. Project Overview

The **Task Management CRUD API** exposes the exact same REST endpoints, request schemas, validation rules, and HTTP status codes built in Assignment 1 (`W2 A1`), while swapping the storage layer from an in-memory Python list to a persistent **SQLite** database (`tasks.db`).

```text
Assignment 1:  Client -> FastAPI Routes -> Python list in memory (lost on restart)
Assignment 2:  Client -> FastAPI Routes -> SQLite database (tasks.db on disk, persists across restarts)
```

### Key Highlights
- **Persistent SQLite Storage**: Tasks are stored in a local SQLite database file (`tasks.db`) using Python's built-in `sqlite3` module. All tasks survive server restarts.
- **Zero-Config Automatic Setup**: On startup, the FastAPI `lifespan` handler automatically creates `tasks.db` and the `tasks` table if missing, and seeds 3 example tasks **only when the table is empty**.
- **Parameterized SQL Queries**: Every read, insert, update, and delete uses `?` parameterized placeholders (never string concatenation) to protect against SQL injection.
- **Unchanged API Contract**: Endpoints (`GET /tasks`, `GET /tasks/{id}`, `POST /tasks`, `PUT /tasks/{id}`, `DELETE /tasks/{id}`), response models, `400`/`404` JSON error format (`{"error": "<message>"}`), and HTTP status codes (`200`, `201`, `204`, `400`, `404`) remain identical to Assignment 1.
- **Interactive Documentation**: Auto-generated Swagger UI available at `/docs`.

---

## 2. Why SQLite Was Chosen

SQLite was chosen as the persistence layer for this stage of the project because:
1. **Single-File, Zero Setup**: The entire database lives in a single file (`tasks.db`) with no separate database server to install, configure, or keep running.
2. **Built Into Python**: Python's standard library includes `sqlite3`, requiring zero external database driver dependencies.
3. **True Disk Persistence**: Unlike an in-memory list, SQLite writes committed transactions directly to disk so tasks survive server stops and restarts.
4. **Clean Separation of Concerns**: Moving from an in-memory array to SQLite proves that storage is an implementation detail behind the API—later migrations to PostgreSQL or MySQL only touch the storage helpers, not the API contract.

---

## 3. Database File Location & Schema

- **Database file path**: `./tasks.db` (created in the project root alongside `main.py`).
- **Git status**: `tasks.db` is listed in `.gitignore` so every clean clone starts fresh and automatically generates its own database on first run.
- **Table schema (`tasks`)**:

| Column | SQLite Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique auto-incremented task ID |
| `title` | `TEXT` | `NOT NULL` | Non-empty task title |
| `done` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Stored as `0` (`false`) / `1` (`true`) |

### First-Run Seeding Behavior
When the server starts (`lifespan` -> `init_db()`):
1. Creates `tasks.db` and the `tasks` table (`CREATE TABLE IF NOT EXISTS tasks ...`).
2. Runs `SELECT COUNT(*) FROM tasks`.
3. Only if the count is `0`, inserts the 3 initial example tasks (`Learn Python`, `Learn FastAPI`, `Build CRUD API`). Restarting the server multiple times does **not** duplicate the seeded rows.

---

## 4. Technology Stack

- **Language:** Python 3.10+ (tested on Python 3.13.5)
- **Web Framework:** [FastAPI](https://fastapi.tiangolo.com/) (v0.141.1)
- **ASGI Server:** [Uvicorn](https://www.uvicorn.org/) (v0.52.3)
- **Database:** SQLite via Python standard library `sqlite3`
- **Data Validation & Schemas:** [Pydantic](https://docs.pydantic.dev/) v2 (v2.10.6)
- **Interactive Docs:** Swagger UI / OpenAPI 3.1

---

## 5. Project Structure

```text
flyrank-w3-a2/
│
├── main.py                  # FastAPI app, SQLite helpers, endpoints, schemas, validation
├── requirements.txt         # Python project dependencies
├── README.md                # Project and database documentation
├── .gitignore               # Ignores .venv/, __pycache__/, *.pyc, .env, tasks.db
├── tasks.db                 # Auto-created at runtime (git-ignored)
│
└── docs/
    ├── db-browser.png       # DB Browser for SQLite screenshot
    ├── swagger-ui.png       # Swagger UI screenshot
    └── stage4_queries.sql   # Stage 4 manual SQL exploration queries & results
```

---

## 6. Installation & Running the Project

### Prerequisites
- Python 3.10 or higher
- Git

### 1. Clone the Repository
```powershell
git clone https://github.com/shivbhardwaj18/flyrank-w2-crud-api.git
cd flyrank-w2-crud-api
```

### 2. Create and Activate Virtual Environment
On Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\activate
```

On macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Start the Server (One Command)
```powershell
python -m uvicorn main:app --reload --port 8000
```

On first startup, `tasks.db` is created automatically with the `tasks` table and 3 seeded tasks—no manual database setup is required.

Once running, the API is accessible at:
- **Root Endpoint:** `http://127.0.0.1:8000/`
- **Interactive Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI Schema:** `http://127.0.0.1:8000/openapi.json`

---

## 7. API Endpoints Reference

| Method | Endpoint | SQL Operation | Success Status | Error Status |
|---|---|---|---|---|
| `GET` | `/` | — (API metadata) | `200 OK` | — |
| `GET` | `/health` | — (Health check) | `200 OK` | — |
| `GET` | `/tasks` | `SELECT id, title, done FROM tasks ORDER BY id` | `200 OK` | — |
| `GET` | `/tasks/{id}` | `SELECT id, title, done FROM tasks WHERE id = ?` | `200 OK` | `404 Not Found` |
| `POST` | `/tasks` | `INSERT INTO tasks (title, done) VALUES (?, ?)` | `201 Created` | `400 Bad Request` |
| `PUT` | `/tasks/{id}` | `UPDATE tasks SET title = ?, done = ? WHERE id = ?` | `200 OK` | `400 Bad Request`, `404 Not Found` |
| `DELETE` | `/tasks/{id}` | `DELETE FROM tasks WHERE id = ?` | `204 No Content` | `404 Not Found` |

---

## 8. Stage 4 — SQL Exploration & Live Reflection

In Stage 4, raw SQL queries were executed directly against `tasks.db` (see [docs/stage4_queries.sql](docs/stage4_queries.sql)) while the FastAPI server was running. Because both the API and direct SQL queries read the exact same `tasks.db` file, updates made directly in SQL appeared immediately in `GET /tasks` without restarting the server.

### Example SQL Query Executed
```sql
SELECT * FROM tasks WHERE done = 1;
```
**What it returned:** On the freshly seeded database, this query returned the single completed task row: `[(3, 'Build CRUD API', 1)]`.

After running `UPDATE tasks SET done = 1;` directly against `tasks.db`, calling `GET http://127.0.0.1:8000/tasks` immediately returned all three tasks with `"done": true` with zero server restart.

### Database Viewer Screenshot (DB Browser for SQLite)
![DB Browser for SQLite](docs/db-browser.png)

---

## 9. Verified `curl -i` Output (Persistence Across Restart)

```powershell
# 1. Create a new task (201 Created)
curl.exe -i -s -X POST http://127.0.0.1:8000/tasks -H "Content-Type: application/json" -d "{\"title\": \"Buy milk\"}"
HTTP/1.1 201 Created
content-type: application/json

{"id":4,"title":"Buy milk","done":false}

# 2. Update task completion status (200 OK)
curl.exe -i -s -X PUT http://127.0.0.1:8000/tasks/4 -H "Content-Type: application/json" -d "{\"done\": true}"
HTTP/1.1 200 OK
content-type: application/json

{"id":4,"title":"Buy milk","done":true}

# 3. Stop Uvicorn, restart Uvicorn, then verify persistence (200 OK)
curl.exe -i -s http://127.0.0.1:8000/tasks
HTTP/1.1 200 OK
content-type: application/json

[{"id":1,"title":"Master Python","done":true},{"id":2,"title":"Learn FastAPI","done":false},{"id":3,"title":"Build CRUD API","done":true},{"id":4,"title":"Buy milk","done":true}]

# 4. Delete task (204 No Content) and verify 404 afterwards
curl.exe -i -s -X DELETE http://127.0.0.1:8000/tasks/4
HTTP/1.1 204 No Content

curl.exe -i -s -X DELETE http://127.0.0.1:8000/tasks/4
HTTP/1.1 404 Not Found
content-type: application/json

{"error":"Task 4 not found"}
```

---

## 10. Swagger UI Interactive Documentation

Visit `http://localhost:8000/docs` while the server is running to explore and test all endpoints interactively:

![Swagger UI Documentation](docs/swagger-ui.png)

---

## 11. Git Commit Progression

### Assignment 1 (W2 A1 — In-Memory CRUD API)
- `2937a4c` — `Stage 0: hello server`
- `5be1f98` — `Stage 1: root and health endpoints`
- `ea9c497` — `Stage 2: read endpoints with 404`
- `4cd8dbd` — `Stage 3: create with validation`
- `45202ed` — `Stage 4: full CRUD`
- `982062c` — `Stage 5: Swagger UI`
- `28b1848` — `Stage 6: publish and docs`

### Assignment 2 (W3 A2 — SQLite Persistence)
- `Stage 0: create SQLite database` — `tasks.db` initialization, `tasks` table schema, idempotent 3-task seed, `.gitignore` update
- `Stage 1: database read endpoints` — `GET /tasks` and `GET /tasks/{id}` via parameterized `SELECT` queries
- `Stage 2: insert into database` — `POST /tasks` via parameterized `INSERT` with persistent `id`
- `Stage 3: update and delete with SQL` — `PUT /tasks/{id}` and `DELETE /tasks/{id}` via parameterized `UPDATE`/`DELETE` and removal of in-memory storage
- `Stage 4: explored SQLite` — Direct SQL queries against `tasks.db` (`docs/stage4_queries.sql`) and live API reflection check
- `Stage 5: database documentation` — Updated `README.md` for SQLite architecture, setup, and verification

### Assignment 3 (W1/W3 A3 — Containerized PostgreSQL & Docker Compose)
- `Stage 0: Postgres in Docker + gitignore` — Run PostgreSQL in Docker (`docker run --name taskdb -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=tasks -p 5432:5432 -v taskdata:/var/lib/postgresql/data -d postgres:16-alpine`) and ensure `.env` is ignored in `.gitignore`

---

## 12. License & Attribution

Developed by **Shiv Bhardwaj** as part of the **FlyRank Backend Internship Program (Week 3, Assignment A2)**.
All code is written for educational and evaluation purposes.
