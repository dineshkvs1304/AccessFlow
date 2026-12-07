import logging

from app.agents.contracts import (
    AgentFailure,
    FailureSource,
)
from app.agents.dependencies import AgentDependencies
from app.agents.state import AgentState

logger = logging.getLogger(__name__)


async def interpret_request(
    state: AgentState,
    dependencies: AgentDependencies,
) -> AgentState:
    try:
        interpretation = await dependencies.interpreter.interpret(state["request"])

        return {
            "interpretation": interpretation,
            "completed_nodes": [
                *state.get("completed_nodes", []),
                "interpret_request",
            ],
        }

    except Exception as exc:
        logger.warning(
            "Request interpretation failed: %s",
            type(exc).__name__,
        )

        return {
            "failures": [
                *state.get("failures", []),
                AgentFailure(
                    node="interpret_request",
                    source=FailureSource.AGENT,
                    code="INTERPRETATION_FAILED",
                    message=("The request could not be interpreted by the configured model."),
                ),
            ]
        }
