from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url

from app.core.config import get_settings


def checkpoint_connection_string() -> str:
    settings = get_settings()

    database_url = make_url(settings.database_url)

    if database_url.get_backend_name() != "postgresql":
        raise ValueError("Workflow checkpoints require PostgreSQL.")

    postgres_url = database_url.set(drivername="postgresql")

    return postgres_url.render_as_string(hide_password=False)


@asynccontextmanager
async def checkpoint_store() -> AsyncIterator[AsyncPostgresSaver]:
    settings = get_settings()

    minimum = settings.workflow_checkpoint_pool_min_size
    maximum = settings.workflow_checkpoint_pool_max_size

    if minimum > maximum:
        raise ValueError("Checkpoint pool minimum exceeds maximum.")

    pool: AsyncConnectionPool[AsyncConnection[dict[str, Any]]] = AsyncConnectionPool(
        conninfo=checkpoint_connection_string(),
        min_size=minimum,
        max_size=maximum,
        open=False,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
    )

    await pool.open()

    try:
        await pool.wait(timeout=15)

        yield AsyncPostgresSaver(pool)

    finally:
        await pool.close()


@contextmanager
def synchronous_checkpoint_store() -> Iterator[PostgresSaver]:
    with PostgresSaver.from_conn_string(checkpoint_connection_string()) as saver:
        yield saver
