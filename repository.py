import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

SEED_TASKS = [
    ("Learn Python", False),
    ("Learn FastAPI", False),
    ("Build CRUD API", True),
]


def _get_database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Copy .env.example to .env and configure DATABASE_URL."
        )
    return url


def _row_to_task(row: dict) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
    }


class PostgresTaskRepository:
    """PostgreSQL implementation of the task storage repository."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        self._database_url = database_url

    @property
    def database_url(self) -> str:
        return self._database_url or _get_database_url()

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self.database_url, row_factory=dict_row) as conn:
            yield conn

    def init_db(self) -> None:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(schema_sql)
                cur.execute("SELECT COUNT(*) AS count FROM tasks")
                count = cur.fetchone()["count"]
                if count == 0:
                    cur.executemany(
                        "INSERT INTO tasks (title, done) VALUES (%s, %s)",
                        SEED_TASKS,
                    )
            conn.commit()

    def list_tasks(self) -> List[dict]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, title, done FROM tasks ORDER BY id")
                rows = cur.fetchall()
        return [_row_to_task(row) for row in rows]

    def get_task(self, task_id: int) -> Optional[dict]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, title, done FROM tasks WHERE id = %s",
                    (task_id,),
                )
                row = cur.fetchone()
        return _row_to_task(row) if row is not None else None

    def create_task(self, title: str) -> dict:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING id, title, done",
                    (title, False),
                )
                row = cur.fetchone()
            conn.commit()
        return _row_to_task(row)

    def update_task(
        self,
        task_id: int,
        title: Optional[str] = None,
        done: Optional[bool] = None,
    ) -> Optional[dict]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, title, done FROM tasks WHERE id = %s",
                    (task_id,),
                )
                existing = cur.fetchone()
                if existing is None:
                    return None

                new_title = title if title is not None else existing["title"]
                new_done = bool(done) if done is not None else bool(existing["done"])

                cur.execute(
                    "UPDATE tasks SET title = %s, done = %s WHERE id = %s RETURNING id, title, done",
                    (new_title, new_done, task_id),
                )
                updated = cur.fetchone()
            conn.commit()
        return _row_to_task(updated)

    def delete_task(self, task_id: int) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
                deleted = cur.rowcount > 0
            conn.commit()
        return deleted


repo = PostgresTaskRepository()
