import argparse
import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.enums import AgentRunStatus
from app.services.checkpoint_service import (
    CheckpointService,
)

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=("Reconcile persisted AccessFlow approval workflows.")
    )

    parser.add_argument(
        "--run-id",
        default=None,
        help="Reconcile a specific workflow.",
    )

    parser.add_argument(
        "--recover-stale",
        action="store_true",
        help="Recover interrupted evaluation runs.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(message)s",
    )

    if args.recover_stale:
        with SessionLocal() as session:
            recovered = CheckpointService(session).recover_stale_evaluations()

        print(f"Stale evaluations recovered: {recovered}")

    if args.run_id:
        run_ids = [args.run_id]

    else:
        with SessionLocal() as session:
            run_ids = list(
                session.scalars(
                    select(AgentRun.id)
                    .where(
                        AgentRun.status.in_(
                            [
                                AgentRunStatus.PENDING_APPROVAL.value,
                                AgentRunStatus.APPROVED.value,
                                AgentRunStatus.REJECTED.value,
                                AgentRunStatus.EXPIRED.value,
                            ]
                        ),
                        select(ApprovalTask.id).where(ApprovalTask.run_id == AgentRun.id).exists(),
                    )
                    .order_by(AgentRun.created_at)
                ).all()
            )

    successful = 0

    failed = 0

    for run_id in run_ids:
        try:
            with SessionLocal() as session:
                result = CheckpointService(session).reconcile(run_id)

            print(f"{result.run_id} | {result.workflow_status} | {result.checkpoint_status}")

            successful += 1

        except Exception:
            logger.exception(
                "Reconciliation failed for %s",
                run_id,
            )

            failed += 1

    print()

    print(f"Reconciled: {successful}")

    print(f"Failed: {failed}")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
