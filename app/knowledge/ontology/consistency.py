from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, XSD
from rdflib.term import Node

from app.knowledge.ontology.contracts import ApprovalRole
from app.knowledge.ontology.graph import AF


class OntologyConsistencyError(ValueError):
    pass


RuleBaseline = tuple[
    str,
    URIRef | None,
    URIRef | None,
    URIRef | None,
    int | None,
    tuple[URIRef, ...],
    bool,
    bool,
    bool,
]


REQUIRED_RULES = {
    AF.StandardDurationRule,
    AF.ProductionReadRule,
    AF.ProductionWriteRule,
    AF.ProductionAdminRule,
    AF.ConfidentialDataRule,
    AF.RestrictedDataRule,
    AF.ContractorAccessRule,
    AF.ContractorProductionAdminRule,
    AF.EmergencyAccessRule,
}


def validate_ontology(
    graph: Graph,
) -> list[str]:
    errors: list[str] = []

    rules = set(
        graph.subjects(
            RDF.type,
            AF.AccessRule,
        )
    )

    for required_rule in REQUIRED_RULES:
        if required_rule not in rules:
            errors.append(f"Required rule missing: {required_rule}")

    relationships = (
        (AF.appliesToEnvironment, AF.Environment),
        (AF.appliesToPermission, AF.Permission),
        (
            AF.appliesToClassification,
            AF.Classification,
        ),
        (AF.requiresApproval, AF.ApprovalRole),
    )

    valid_approval_codes = {role.value for role in ApprovalRole}

    for rule in rules:
        policy_ids = list(graph.objects(rule, AF.policyId))

        descriptions = list(
            graph.objects(
                rule,
                AF.ruleDescription,
            )
        )

        if (
            len(policy_ids) != 1
            or not isinstance(policy_ids[0], Literal)
            or not str(policy_ids[0]).strip()
        ):
            errors.append(f"Invalid policy identifier: {rule}")

        if len(descriptions) != 1 or not str(descriptions[0]).strip():
            errors.append(f"Invalid rule description: {rule}")

        durations = list(
            graph.objects(
                rule,
                AF.maxDurationDays,
            )
        )

        if len(durations) > 1:
            errors.append(f"Multiple duration limits: {rule}")

        for duration in durations:
            if (
                not isinstance(duration, Literal)
                or duration.datatype != XSD.integer
                or not isinstance(duration.toPython(), int)
                or not 1 <= duration.toPython() <= 90
            ):
                errors.append(f"Invalid duration limit: {rule}")

        for predicate in (
            AF.contractorOnly,
            AF.emergencyOnly,
            AF.requiresManualReview,
        ):
            values = list(graph.objects(rule, predicate))

            if len(values) > 1:
                errors.append(f"Multiple boolean values: {rule}")

            for value in values:
                if (
                    not isinstance(value, Literal)
                    or value.datatype != XSD.boolean
                    or not isinstance(value.toPython(), bool)
                ):
                    errors.append(f"Invalid boolean value: {rule}")

        for predicate, target_class in relationships:
            relationship_targets = list(graph.objects(rule, predicate))

            if predicate != AF.requiresApproval and len(relationship_targets) > 1:
                errors.append(f"Multiple matching conditions: {rule}")

            for target in relationship_targets:
                if (
                    not isinstance(target, URIRef)
                    or (
                        target,
                        RDF.type,
                        target_class,
                    )
                    not in graph
                ):
                    errors.append(f"Invalid relationship target: {rule}")
                    continue

                codes = list(graph.objects(target, AF.code))

                if (
                    len(codes) != 1
                    or not isinstance(codes[0], Literal)
                    or not str(codes[0]).strip()
                ):
                    errors.append(f"Invalid relationship code: {target}")
                    continue

                if predicate == AF.requiresApproval and str(codes[0]) not in valid_approval_codes:
                    errors.append(f"Unknown approval authority: {target}")

    # Fixed baseline for the demonstration enterprise.
    # Intentional policy changes require a corresponding baseline review.
    baseline: dict[URIRef, RuleBaseline] = {
        AF.StandardDurationRule: (
            "TMP-001",
            None,
            None,
            None,
            90,
            (),
            False,
            False,
            False,
        ),
        AF.ProductionReadRule: (
            "PROD-001",
            AF.Production,
            AF.Read,
            None,
            None,
            (AF.ResourceOwner,),
            False,
            False,
            False,
        ),
        AF.ProductionWriteRule: (
            "PROD-001",
            AF.Production,
            AF.Write,
            None,
            7,
            (AF.ResourceOwner, AF.InformationSecurity),
            False,
            False,
            False,
        ),
        AF.ProductionAdminRule: (
            "PROD-001",
            AF.Production,
            AF.Admin,
            None,
            1,
            (AF.ResourceOwner, AF.SecurityAdministrator),
            False,
            False,
            False,
        ),
        AF.ConfidentialDataRule: (
            "DATA-001",
            None,
            None,
            AF.Confidential,
            None,
            (AF.ResourceOwner,),
            False,
            False,
            False,
        ),
        AF.RestrictedDataRule: (
            "DATA-001",
            None,
            None,
            AF.Restricted,
            None,
            (AF.ResourceOwner, AF.InformationSecurity),
            False,
            False,
            False,
        ),
        AF.ContractorAccessRule: (
            "EXT-001",
            None,
            None,
            None,
            None,
            (AF.BusinessSponsor, AF.ResourceOwner),
            True,
            False,
            True,
        ),
        AF.ContractorProductionAdminRule: (
            "EXT-001",
            AF.Production,
            AF.Admin,
            None,
            None,
            (),
            True,
            False,
            True,
        ),
        AF.EmergencyAccessRule: (
            "INC-001",
            None,
            None,
            None,
            None,
            (AF.SecurityAdministrator,),
            False,
            True,
            True,
        ),
    }

    for baseline_rule, spec in baseline.items():
        (
            policy,
            env,
            perm,
            classification,
            days,
            approvals,
            contractor,
            emergency,
            manual,
        ) = spec

        expected: dict[URIRef, set[Node]] = {
            AF.policyId: {Literal(policy)},
            AF.appliesToEnvironment: {env} if env else set(),
            AF.appliesToPermission: {perm} if perm else set(),
            AF.appliesToClassification: ({classification} if classification else set()),
            AF.maxDurationDays: ({Literal(days)} if days is not None else set()),
            AF.requiresApproval: set(approvals),
            AF.contractorOnly: ({Literal(True)} if contractor else set()),
            AF.emergencyOnly: ({Literal(True)} if emergency else set()),
            AF.requiresManualReview: ({Literal(True)} if manual else set()),
        }

        for baseline_predicate, expected_targets in expected.items():
            actual_targets = set(
                graph.objects(
                    baseline_rule,
                    baseline_predicate,
                )
            )

            if actual_targets != expected_targets:
                errors.append(f"Baseline rule mismatch: {baseline_rule} {baseline_predicate}")

    return sorted(errors)


def ensure_ontology_consistency(
    graph: Graph,
) -> None:
    errors = validate_ontology(graph)

    if errors:
        raise OntologyConsistencyError("\n".join(errors))
