from fastapi import FastAPI

from app.api.routes import (
    access_requests,
    agent,
    approvals,
    audit,
    auth,
    employees,
    enterprise,
    grants,
    health,
    knowledge,
    policy,
    resources,
    workflows,
)
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=("Enterprise access request workflow automation."),
        debug=settings.debug,
    )

    routers = (
        health.router,
        auth.router,
        employees.router,
        resources.router,
        access_requests.router,
        audit.router,
        enterprise.router,
        knowledge.router,
        policy.router,
        agent.router,
        approvals.router,
        workflows.router,
        grants.router,
    )

    for router in routers:
        application.include_router(
            router,
            prefix="/api/v1",
        )

    return application


app = create_app()
