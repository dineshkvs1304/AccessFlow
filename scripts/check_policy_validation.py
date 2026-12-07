from app.knowledge.ontology.contracts import ValidationContext
from app.knowledge.ontology.graph import get_ontology
from app.knowledge.ontology.validator import PolicyValidator


def main() -> None:
    validator = PolicyValidator(get_ontology())

    base = {
        "employee_code": "EMP001",
        "employee_active": True,
        "employee_department": "platform_engineering",
        "employee_role": "software_engineer",
        "resource_code": "RES001",
        "resource_environment": "production",
        "resource_classification": "restricted",
        "resource_owner_department": "platform_engineering",
        "permission": "read",
        "duration_days": 5,
        "justification": "Investigate production service failures.",
    }

    scenarios = [
        (
            "Valid production read request",
            {},
        ),
        (
            "Production write request",
            {
                "permission": "write",
                "duration_days": 5,
            },
        ),
        (
            "Excessive production write duration",
            {
                "permission": "write",
                "duration_days": 15,
            },
        ),
        (
            "Production administrative access",
            {
                "permission": "admin",
                "duration_days": 1,
            },
        ),
        (
            "Inactive employee",
            {
                "employee_active": False,
            },
        ),
        (
            "Contractor access",
            {
                "employee_role": "contractor",
            },
        ),
        (
            "Emergency without incident identifier",
            {
                "is_emergency": True,
            },
        ),
        (
            "Emergency with incident identifier",
            {
                "is_emergency": True,
                "incident_id": "INC-2026-001",
            },
        ),
    ]

    for title, changes in scenarios:
        context = ValidationContext.model_validate({**base, **changes})

        result = validator.validate(context)

        print(f"\n{'=' * 60}")
        print(title)
        print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
