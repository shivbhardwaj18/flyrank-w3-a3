from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator

from repository import repo


@asynccontextmanager
async def lifespan(app: FastAPI):
    repo.init_db()
    yield


app = FastAPI(
    title="Task Management CRUD API",
    description="FlyRank Backend Track — W3 A3: Task Management CRUD API backed by PostgreSQL in Docker.",
    version="3.0.0",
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
    description="Returns the full list of tasks stored in the PostgreSQL database."
)
def get_tasks():
    return repo.list_tasks()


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
    task = repo.get_task(id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {id} not found"}
        )
    return task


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
    created = repo.create_task(payload.title)
    return JSONResponse(status_code=201, content=created)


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
    updated = repo.update_task(id, title=payload.title, done=payload.done)
    if updated is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {id} not found"}
        )
    return updated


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
    deleted = repo.delete_task(id)
    if not deleted:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {id} not found"}
        )
    return Response(status_code=204)
