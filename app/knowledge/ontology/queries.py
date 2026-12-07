from rdflib import Graph, Literal
from rdflib.query import ResultRow

from app.knowledge.ontology.contracts import (
    ApprovalRole,
    PolicyRule,
    ValidationContext,
)

APPLICABLE_RULES_QUERY = """
PREFIX af: <https://accessflow.example/ontology#>

SELECT DISTINCT
    ?rule
    ?policyId
    ?description
    ?maxDays
    ?approvalCode
    ?manualReview
WHERE {
    ?rule a af:AccessRule ;
          af:policyId ?policyId ;
          af:ruleDescription ?description .

    OPTIONAL {
        ?rule af:appliesToEnvironment ?environment .
        ?environment af:code ?environmentCode .
    }

    OPTIONAL {
        ?rule af:appliesToPermission ?permission .
        ?permission af:code ?permissionCode .
    }

    OPTIONAL {
        ?rule af:appliesToClassification ?classification .
        ?classification af:code ?classificationCode .
    }

    OPTIONAL {
        ?rule af:contractorOnly ?contractorOnly .
    }

    OPTIONAL {
        ?rule af:emergencyOnly ?emergencyOnly .
    }

    OPTIONAL {
        ?rule af:maxDurationDays ?maxDays .
    }

    OPTIONAL {
        ?rule af:requiresManualReview ?manualReview .
    }

    OPTIONAL {
        ?rule af:requiresApproval ?approval .
        ?approval af:code ?approvalCode .
    }

    FILTER (
        !BOUND(?environmentCode) ||
        ?environmentCode = ?targetEnvironment
    )

    FILTER (
        !BOUND(?permissionCode) ||
        ?permissionCode = ?targetPermission
    )

    FILTER (
        !BOUND(?classificationCode) ||
        ?classificationCode = ?targetClassification
    )

    FILTER (
        !BOUND(?contractorOnly) ||
        ?contractorOnly = false ||
        ?isContractor = true
    )

    FILTER (
        !BOUND(?emergencyOnly) ||
        ?emergencyOnly = false ||
        ?isEmergency = true
    )
}
ORDER BY ?rule ?approvalCode
"""

ALL_RULES_QUERY = """
PREFIX af: <https://accessflow.example/ontology#>

SELECT DISTINCT ?rule ?policyId ?description
WHERE {
    ?rule a af:AccessRule ;
          af:policyId ?policyId ;
          af:ruleDescription ?description .
}
ORDER BY ?rule
"""


class OntologyQueries:
    def __init__(self, graph: Graph) -> None:
        self.graph = graph

    def applicable_rules(
        self,
        context: ValidationContext,
    ) -> list[PolicyRule]:
        bindings = {
            "targetEnvironment": Literal(context.resource_environment.value),
            "targetPermission": Literal(context.permission.value),
            "targetClassification": Literal(context.resource_classification.value),
            "isContractor": Literal(context.employee_role.lower() == "contractor"),
            "isEmergency": Literal(context.is_emergency),
        }

        response = self.graph.query(
            APPLICABLE_RULES_QUERY,
            initBindings=bindings,
        )

        rules: dict[str, PolicyRule] = {}

        for row in response:
            if not isinstance(row, ResultRow):
                continue

            rule_id = str(row["rule"]).rsplit("#", 1)[-1]

            max_days = row["maxDays"]
            manual_review = row["manualReview"]
            approval_code = row["approvalCode"]

            if rule_id not in rules:
                rules[rule_id] = PolicyRule(
                    rule_id=rule_id,
                    policy_id=str(row["policyId"]),
                    description=str(row["description"]),
                    max_duration_days=(int(str(max_days)) if max_days is not None else None),
                    requires_manual_review=(str(manual_review).lower() == "true"),
                )

            if approval_code is not None:
                approval = ApprovalRole(str(approval_code))

                if approval not in rules[rule_id].required_approvals:
                    rules[rule_id].required_approvals.append(approval)

        return list(rules.values())

    def list_rules(self) -> list[dict[str, str]]:
        response = self.graph.query(ALL_RULES_QUERY)

        rules: list[dict[str, str]] = []

        for row in response:
            if not isinstance(row, ResultRow):
                continue

            rules.append(
                {
                    "rule_id": str(row["rule"]).rsplit("#", 1)[-1],
                    "policy_id": str(row["policyId"]),
                    "description": str(row["description"]),
                }
            )

        return rules
