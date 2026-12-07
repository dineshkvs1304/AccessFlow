from pathlib import Path

from app.agents.dependencies import get_agent_dependencies
from app.agents.workflow import build_workflow


def main() -> None:
    graph = build_workflow(get_agent_dependencies())

    mermaid = graph.get_graph().draw_mermaid()

    destination = Path("docs/agent-workflow.mmd")

    destination.write_text(
        mermaid,
        encoding="utf-8",
    )

    print(mermaid)

    print(f"\nWorkflow diagram saved to {destination}")


if __name__ == "__main__":
    main()
