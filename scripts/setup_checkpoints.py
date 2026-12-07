import asyncio

from app.agents.checkpoints import checkpoint_store


async def main() -> None:
    async with checkpoint_store() as saver:
        await saver.setup()

    print("LangGraph PostgreSQL checkpoint storage initialized successfully.")


if __name__ == "__main__":
    import sys

    if sys.platform == "win32":
        asyncio.run(
            main(),
            loop_factory=asyncio.SelectorEventLoop,
        )
    else:
        asyncio.run(main())
