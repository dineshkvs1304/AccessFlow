from sqlalchemy import func, inspect, select

from app.db.session import SessionLocal, engine
from app.models.access_grant import AccessGrant
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.employee import Employee
from app.models.resource import Resource

REQUIRED_TABLES = {
    "employees",
    "resources",
    "access_requests",
    "audit_events",
    "agent_runs",
    "approval_tasks",
    "access_grants",
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
    "checkpoint_migrations",
}


def main() -> None:
    inspector = inspect(engine)

    tables = set(inspector.get_table_names())

    missing = REQUIRED_TABLES - tables

    if missing:
        raise RuntimeError(f"Missing database tables: {sorted(missing)}")

    print("Required database tables verified.")

    models = (
        Employee,
        Resource,
        AccessRequest,
        AgentRun,
        ApprovalTask,
        AccessGrant,
    )

    with SessionLocal() as session:
        for model in models:
            count = session.scalar(select(func.count()).select_from(model))

            print(f"{model.__tablename__}: {count}")

    print("Workflow persistence foundation is ready.")


if __name__ == "__main__":
    main()
