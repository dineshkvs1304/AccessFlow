import asyncio
import os
from typing import TypedDict
from uuid import uuid4

import pytest
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.agents.checkpoints import checkpoint_store

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1",
    reason="Requires PostgreSQL checkpoint storage.",
)


class CheckpointTestState(TypedDict, total=False):
    request: str
    decision: str


def wait_for_decision(
    state: CheckpointTestState,
) -> CheckpointTestState:
    decision = interrupt(
        {
            "request": state["request"],
            "message": "Human decision required.",
        }
    )

    return {"decision": str(decision)}


def create_test_builder() -> StateGraph:
    builder = StateGraph(CheckpointTestState)

    builder.add_node(
        "wait_for_decision",
        wait_for_decision,
    )

    builder.add_edge(
        START,
        "wait_for_decision",
    )

    builder.add_edge(
        "wait_for_decision",
        END,
    )

    return builder


def test_checkpoint_survives_reconnection() -> None:
    asyncio.run(
        verify_checkpoint_reconnection(),
        loop_factory=asyncio.SelectorEventLoop,
    )


async def verify_checkpoint_reconnection() -> None:
    thread_id = f"test-{uuid4()}"

    config: RunnableConfig = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    try:
        async with checkpoint_store() as saver:
            graph = create_test_builder().compile(checkpointer=saver)

            result = await graph.ainvoke(
                {"request": "Test access request"},
                config=config,
            )

            assert "__interrupt__" in result

            assert "decision" not in result

        async with checkpoint_store() as saver:
            graph = create_test_builder().compile(checkpointer=saver)

            snapshot = await graph.aget_state(config)

            assert snapshot.next

            result = await graph.ainvoke(
                Command(resume="approved"),
                config=config,
            )

            assert result["decision"] == "approved"

            snapshot = await graph.aget_state(config)

            assert not snapshot.next

    finally:
        async with checkpoint_store() as saver:
            await saver.adelete_thread(thread_id)
