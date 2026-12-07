import logging
import random
import time
from collections.abc import Callable
from typing import TypeVar

from app.tools.errors import ToolExecutionError

T = TypeVar("T")

logger = logging.getLogger(__name__)


def execute_with_retry(
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.25,
) -> tuple[T, int]:
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least one.")

    if base_delay < 0:
        raise ValueError("base_delay cannot be negative.")

    for attempt in range(1, max_attempts + 1):
        try:
            return operation(), attempt

        except ToolExecutionError as exc:
            exc.attempts = attempt

            if not exc.retryable or attempt == max_attempts:
                raise

            delay = min(
                base_delay * (2 ** (attempt - 1)),
                5.0,
            )

            jitter = random.uniform(0, delay * 0.1)

            logger.warning(
                "Tool retry scheduled: attempt=%s category=%s",
                attempt,
                exc.category.value,
            )

            time.sleep(delay + jitter)

    raise RuntimeError("Retry execution ended unexpectedly.")
