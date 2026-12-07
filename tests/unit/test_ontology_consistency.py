from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF

from app.knowledge.ontology.consistency import (
    OntologyConsistencyError,
    ensure_ontology_consistency,
    validate_ontology,
)
from app.knowledge.ontology.graph import AF, load_ontology


@pytest.fixture
def graph() -> Graph:
    return load_ontology(Path("data/ontology"))


def test_valid_ontology(
    graph: Graph,
) -> None:
    assert validate_ontology(graph) == []


def test_missing_required_rule(
    graph: Graph,
) -> None:
    graph.remove(
        (
            AF.ProductionWriteRule,
            RDF.type,
            AF.AccessRule,
        )
    )

    errors = validate_ontology(graph)

    assert any("Required rule missing" in error for error in errors)


def test_missing_policy_identifier(
    graph: Graph,
) -> None:
    graph.remove(
        (
            AF.ProductionReadRule,
            AF.policyId,
            None,
        )
    )

    errors = validate_ontology(graph)

    assert any("Invalid policy identifier" in error for error in errors)


def test_invalid_duration(
    graph: Graph,
) -> None:
    graph.set(
        (
            AF.ProductionWriteRule,
            AF.maxDurationDays,
            Literal(-5),
        )
    )

    errors = validate_ontology(graph)

    assert any("Invalid duration limit" in error for error in errors)


def test_unknown_approval_relationship(
    graph: Graph,
) -> None:
    graph.add(
        (
            AF.ProductionWriteRule,
            AF.requiresApproval,
            AF.UnknownAuthority,
        )
    )

    errors = validate_ontology(graph)

    assert any("Invalid relationship target" in error for error in errors)


def test_inconsistent_ontology_is_rejected(
    graph: Graph,
) -> None:
    graph.remove(
        (
            AF.StandardDurationRule,
            None,
            None,
        )
    )

    with pytest.raises(OntologyConsistencyError):
        ensure_ontology_consistency(graph)


def test_multiple_duration_limits(
    graph: Graph,
) -> None:
    graph.add(
        (
            AF.ProductionWriteRule,
            AF.maxDurationDays,
            Literal(15),
        )
    )

    errors = validate_ontology(graph)

    assert any("Multiple duration limits" in error for error in errors)


@pytest.mark.parametrize(
    "predicate",
    [AF.maxDurationDays, AF.requiresApproval, AF.appliesToPermission, AF.appliesToEnvironment],
)
def test_removed_production_write_condition(graph: Graph, predicate: URIRef) -> None:
    graph.remove((AF.ProductionWriteRule, predicate, None))
    assert any("Baseline rule mismatch" in error for error in validate_ontology(graph))
