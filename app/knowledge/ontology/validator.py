from rdflib import Graph

from app.knowledge.ontology.consistency import (
    ensure_ontology_consistency,
)
from app.knowledge.ontology.contracts import (
    ApprovalRole,
    PolicyValidationResult,
    PolicyViolation,
    ValidationContext,
    ValidationDecision,
)
from app.knowledge.ontology.queries import OntologyQueries


class PolicyValidator:
    def __init__(self, graph: Graph) -> None:
        ensure_ontology_consistency(graph)

        self.queries = OntologyQueries(graph)

    def validate(
        self,
        context: ValidationContext,
    ) -> PolicyValidationResult:
        rules = self.queries.applicable_rules(context)

        violations: list[PolicyViolation] = []
        review_reasons: list[str] = []

        approvals: set[ApprovalRole] = set()

        policy_ids = {
            "IAM-001",
            "APR-001",
        }

        duration_limits = [90]

        for rule in rules:
            policy_ids.add(rule.policy_id)

            approvals.update(rule.required_approvals)

            if rule.max_duration_days is not None:
                duration_limits.append(rule.max_duration_days)

                if context.duration_days > rule.max_duration_days:
                    violations.append(
                        PolicyViolation(
                            code="DURATION_LIMIT_EXCEEDED",
                            policy_id=rule.policy_id,
                            message=(
                                f"Requested duration of "
                                f"{context.duration_days} days "
                                f"exceeds the permitted "
                                f"{rule.max_duration_days} days."
                            ),
                        )
                    )

            if rule.requires_manual_review:
                review_reasons.append(rule.description)

        if not context.employee_active:
            violations.append(
                PolicyViolation(
                    code="INACTIVE_EMPLOYEE",
                    policy_id="IAM-001",
                    message=("Inactive employees cannot receive access."),
                )
            )

        if context.is_emergency:
            policy_ids.add("INC-001")

            if not (context.incident_id and context.incident_id.strip()):
                violations.append(
                    PolicyViolation(
                        code="MISSING_INCIDENT_ID",
                        policy_id="INC-001",
                        message=("Emergency access requires an incident identifier."),
                    )
                )

        review_reasons.append("Verify business justification and least privilege.")

        if violations:
            decision = ValidationDecision.DENIED

        elif any(rule.requires_manual_review for rule in rules):
            decision = ValidationDecision.MANUAL_REVIEW

        else:
            decision = ValidationDecision.ELIGIBLE

        return PolicyValidationResult(
            employee_code=context.employee_code,
            resource_code=context.resource_code,
            decision=decision,
            required_approvals=sorted(
                approvals,
                key=lambda role: role.value,
            ),
            applicable_policy_ids=sorted(policy_ids),
            matched_rules=sorted(rule.rule_id for rule in rules),
            max_duration_days=min(duration_limits),
            violations=violations,
            review_reasons=list(dict.fromkeys(review_reasons)),
        )
