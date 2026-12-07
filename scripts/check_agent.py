import argparse
import asyncio
from getpass import getpass

import httpx


async def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate an enterprise access request.")

    parser.add_argument(
        "request_id",
        type=int,
    )

    parser.add_argument(
        "--employee",
        default="EMP001",
    )

    args = parser.parse_args()

    password = getpass("Employee password: ")

    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000/api/v1/",
        timeout=190,
    ) as client:
        token_response = await client.post(
            "auth/token",
            data={
                "username": args.employee,
                "password": password,
            },
        )

        token_response.raise_for_status()

        token = token_response.json()["access_token"]

        response = await client.post(
            f"agent/evaluate/{args.request_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        print(f"HTTP status: {response.status_code}")

        import json

        print(
            json.dumps(
                response.json(),
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
