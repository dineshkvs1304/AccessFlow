from uuid import uuid4

import pytest
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.agents.approval_workflow import (
    build_approval_workflow,
    route_approval_decision,
)
from app.agents.nodes.human_approval import (
    HumanApprovalState,
    mark_approval_complete,
    mark_approval_terminated,
)


def make_state() -> HumanApprovalState:
    return {
        "run_id": str(uuid4()),
        "request_id": 1,
        "required_roles": [
            "resource_owner",
            "information_security",
        ],
        "stage": "awaiting_human_approval",
    }


def make_config() -> RunnableConfig:
    return {
        "configurable": {
            "thread_id": str(uuid4()),
        }
    }


def test_graph_interrupts_for_human_approval() -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    config = make_config()

    result = graph.invoke(
        make_state(),
        config,
    )

    assert "__interrupt__" in result

    snapshot = graph.get_state(config)

    assert snapshot.next == ("human_approval",)


def test_graph_resumes_after_approval() -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    config = make_config()

    graph.invoke(make_state(), config)

    result = graph.invoke(
        Command(resume="approved"),
        config,
    )

    assert result["decision"] == "approved"

    assert result["stage"] == "ready_for_revalidation"

    assert not graph.get_state(config).next


@pytest.mark.parametrize(
    "decision",
    ["rejected", "expired"],
)
def test_graph_terminates_without_approval(
    decision: str,
) -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    config = make_config()

    graph.invoke(make_state(), config)

    result = graph.invoke(
        Command(resume=decision),
        config,
    )

    assert result["stage"] == "terminated"

    assert not graph.get_state(config).next


def test_invalid_resume_payload_rejected() -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    config = make_config()

    graph.invoke(make_state(), config)

    with pytest.raises(ValueError):
        graph.invoke(
            Command(resume="provision"),
            config,
        )


def test_missing_decision_rejected() -> None:
    with pytest.raises(ValueError):
        route_approval_decision({})


def test_approval_completion_requires_approval() -> None:
    with pytest.raises(ValueError):
        mark_approval_complete({"decision": "rejected"})


def test_termination_requires_terminal_decision() -> None:
    with pytest.raises(ValueError):
        mark_approval_terminated({"decision": "approved"})


def test_interrupt_contains_required_roles() -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    config = make_config()

    state = make_state()

    result = graph.invoke(
        state,
        config,
    )

    payload = result["__interrupt__"][0].value

    assert payload["run_id"] == state["run_id"]

    assert payload["required_roles"] == state["required_roles"]


def test_graph_threads_are_isolated() -> None:
    graph = build_approval_workflow().compile(checkpointer=InMemorySaver())

    first_config = make_config()

    second_config = make_config()

    first_state = make_state()

    second_state = make_state()

    graph.invoke(first_state, first_config)

    graph.invoke(second_state, second_config)

    graph.invoke(
        Command(resume="approved"),
        first_config,
    )

    assert not graph.get_state(first_config).next

    assert graph.get_state(second_config).next == ("human_approval",)
