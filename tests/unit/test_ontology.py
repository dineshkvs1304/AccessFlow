from pathlib import Path
from typing import Any

import pytest
from rdflib import Graph
from rdflib.namespace import OWL, RDF

from app.knowledge.ontology.contracts import (
    ApprovalRole,
    ValidationContext,
)
from app.knowledge.ontology.graph import AF, load_ontology
from app.knowledge.ontology.queries import OntologyQueries


@pytest.fixture(scope="module")
def graph() -> Graph:
    return load_ontology(Path("data/ontology"))


@pytest.fixture
def queries(graph: Graph) -> OntologyQueries:
    return OntologyQueries(graph)


def make_context(
    **changes: Any,
) -> ValidationContext:
    values = {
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

    return ValidationContext.model_validate({**values, **changes})


def test_ontology_loads(
    graph: Graph,
) -> None:
    assert len(graph) > 0


def test_employee_class_exists(
    graph: Graph,
) -> None:
    assert (
        AF.Employee,
        RDF.type,
        OWL.Class,
    ) in graph


def test_contractor_class_exists(
    graph: Graph,
) -> None:
    assert (
        AF.Contractor,
        RDF.type,
        OWL.Class,
    ) in graph


def test_nine_access_rules(
    queries: OntologyQueries,
) -> None:
    assert len(queries.list_rules()) == 9


def test_production_read_rule(
    queries: OntologyQueries,
) -> None:
    rules = queries.applicable_rules(make_context())

    rule_ids = {rule.rule_id for rule in rules}

    assert "ProductionReadRule" in rule_ids
    assert "ProductionWriteRule" not in rule_ids


def test_production_write_rule(
    queries: OntologyQueries,
) -> None:
    rules = queries.applicable_rules(make_context(permission="write"))

    rule = next(rule for rule in rules if rule.rule_id == "ProductionWriteRule")

    assert rule.max_duration_days == 7

    assert set(rule.required_approvals) == {
        ApprovalRole.RESOURCE_OWNER,
        ApprovalRole.INFORMATION_SECURITY,
    }


def test_development_excludes_production_rules(
    queries: OntologyQueries,
) -> None:
    rules = queries.applicable_rules(
        make_context(
            resource_environment="development",
            resource_classification="internal",
        )
    )

    assert not any(rule.rule_id.startswith("Production") for rule in rules)


def test_contractor_rules(
    queries: OntologyQueries,
) -> None:
    rules = queries.applicable_rules(make_context(employee_role="contractor"))

    assert any(rule.rule_id == "ContractorAccessRule" for rule in rules)


def test_emergency_rules(
    queries: OntologyQueries,
) -> None:
    rules = queries.applicable_rules(make_context(is_emergency=True))

    assert any(rule.rule_id == "EmergencyAccessRule" for rule in rules)


def test_missing_ontology_directory(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError):
        load_ontology(tmp_path / "missing")
