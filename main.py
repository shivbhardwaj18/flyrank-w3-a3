import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Iterator, List, Optional
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator

from repository import repo

DB_PATH = Path(__file__).resolve().parent / "tasks.db"

SEED_TASKS = [
    ("Learn Python", 0),
    ("Learn FastAPI", 0),
    ("Build CRUD API", 1),
]


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_task(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
    }


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done BOOLEAN NOT NULL DEFAULT 0
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO tasks (title, done) VALUES (?, ?)",
                SEED_TASKS,
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    repo.init_db()
    init_db()
    yield


app = FastAPI(
    title="Task Management CRUD API",
    description="FlyRank Backend Track — W3 A2: Task Management CRUD API backed by SQLite.",
    version="2.0.0",
    lifespan=lifespan,
)


# --- Schemas ---

class TaskResponse(BaseModel):
    id: int = Field(..., description="Unique task identifier", example=1)
    title: str = Field(..., description="Task title", example="Learn Python")
    done: bool = Field(..., description="Task completion status", example=False)


class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message description", example="Task 99 not found")


class RootResponse(BaseModel):
    name: str = Field(..., example="Task API")
    version: str = Field(..., example="1.0")
    endpoints: List[str] = Field(..., example=["/tasks"])


class HealthResponse(BaseModel):
    status: str = Field(..., example="ok")


class TaskCreate(BaseModel):
    title: str = Field(..., description="Task title (must be a non-empty string)", example="Buy milk")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("Title must be a string")
        if not v.strip():
            raise ValueError("Title is required")
        return v.strip()


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(
        default=None,
        description="Updated task title (must be a non-empty string)",
        example="Learn FastAPI advanced"
    )
    done: Optional[StrictBool] = Field(
        default=None,
        description="Updated task completion status (boolean only)",
        example=True
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not isinstance(v, str):
                raise ValueError("Title must be a string")
            if not v.strip():
                raise ValueError("Title cannot be empty")
            return v.strip()
        return v

    @model_validator(mode="before")
    @classmethod
    def check_non_empty(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Invalid request body")
        if not data:
            raise ValueError("Request body cannot be empty")
        if "title" not in data and "done" not in data:
            raise ValueError("At least one field ('title' or 'done') must be provided")
        if "title" in data and data["title"] is None:
            raise ValueError("Title must be a string")
        if "done" in data and data["done"] is None:
            raise ValueError("Done must be a boolean")
        return data


# --- Exception Handlers ---

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if errors:
        first = errors[0]
        err_type = first.get("type", "")
        msg = first.get("msg", "")
        if "Value error, " in msg:
            error_message = msg.replace("Value error, ", "")
        elif "bool" in err_type:
            error_message = "Done must be a boolean"
        elif "string" in err_type:
            error_message = "Title must be a string"
        elif err_type == "missing":
            loc = first.get("loc", [])
            field_name = loc[-1] if loc else "title"
            error_message = f"{str(field_name).capitalize()} is required"
        elif "json_invalid" in err_type:
            error_message = "Invalid JSON body"
        else:
            error_message = "Invalid request body"
    else:
        error_message = "Invalid request body"
    return JSONResponse(status_code=400, content={"error": error_message})


# --- Endpoints ---

@app.get(
    "/",
    response_model=RootResponse,
    tags=["General"],
    summary="Root Information",
    description="Returns basic API metadata and list of available endpoints."
)
def read_root():
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks"]
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["General"],
    summary="Health Check",
    description="Health check endpoint verifying server availability."
)
def read_health():
    return {
        "status": "ok"
    }


@app.get(
    "/tasks",
    response_model=List[TaskResponse],
    tags=["Tasks"],
    summary="Get All Tasks",
    description="Returns the full list of tasks stored in the SQLite database."
)
def get_tasks():
    with get_connection() as conn:
        rows = conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
    return [row_to_task(row) for row in rows]


@app.get(
    "/tasks/{id}",
    response_model=TaskResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Task not found"}
    },
    tags=["Tasks"],
    summary="Get Task by ID",
    description="Returns a single task by its integer ID. Returns 404 if not found."
)
def get_task(id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()
    if row is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {id} not found"}
        )
    return row_to_task(row)


@app.post(
    "/tasks",
    status_code=201,
    response_model=TaskResponse,
    responses={
        201: {"description": "Task created successfully"},
        400: {"model": ErrorResponse, "description": "Validation error (missing/empty/invalid title)"}
    },
    tags=["Tasks"],
    summary="Create a Task",
    description="Creates a new task. Automatically assigns next available ID and sets done to false."
)
def create_task(payload: TaskCreate):
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            (payload.title, 0),
        )
        row = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return JSONResponse(status_code=201, content=row_to_task(row))


@app.put(
    "/tasks/{id}",
    response_model=TaskResponse,
    responses={
        200: {"description": "Task updated successfully"},
        400: {"model": ErrorResponse, "description": "Validation error (empty body or invalid field types)"},
        404: {"model": ErrorResponse, "description": "Task not found"}
    },
    tags=["Tasks"],
    summary="Update a Task",
    description="Updates title and/or done status of an existing task by ID."
)
def update_task(id: int, payload: TaskUpdate):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()
        if existing is None:
            return JSONResponse(
                status_code=404,
                content={"error": f"Task {id} not found"}
            )
        new_title = payload.title if payload.title is not None else existing["title"]
        new_done = int(payload.done) if payload.done is not None else existing["done"]
        conn.execute(
            "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
            (new_title, new_done, id),
        )
        updated = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()
    return row_to_task(updated)


@app.delete(
    "/tasks/{id}",
    status_code=204,
    responses={
        204: {"description": "Task deleted successfully (empty response body)"},
        404: {"model": ErrorResponse, "description": "Task not found"}
    },
    tags=["Tasks"],
    summary="Delete a Task",
    description="Deletes a task by ID. Returns HTTP 204 with an empty body."
)
def delete_task(id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (id,))
    if cursor.rowcount == 0:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {id} not found"}
        )
    return Response(status_code=204)
