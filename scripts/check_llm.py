import asyncio

from app.agents.contracts import AgentRequest
from app.agents.llm import GroqRequestInterpreter


async def main() -> None:
    interpreter = GroqRequestInterpreter()

    request = AgentRequest(
        request_id=1,
        employee_code="EMP001",
        resource_code="RES001",
        permission="write",
        duration_days=5,
        justification=(
            "Investigate production service failures and repair incorrect database records."
        ),
    )

    result = await interpreter.interpret(request)

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
