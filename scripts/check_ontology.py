from rdflib.namespace import OWL, RDF

from app.knowledge.ontology.contracts import ValidationContext
from app.knowledge.ontology.graph import get_ontology
from app.knowledge.ontology.queries import OntologyQueries


def main() -> None:
    graph = get_ontology()

    queries = OntologyQueries(graph)

    classes = set(graph.subjects(RDF.type, OWL.Class))

    object_properties = set(
        graph.subjects(
            RDF.type,
            OWL.ObjectProperty,
        )
    )

    datatype_properties = set(
        graph.subjects(
            RDF.type,
            OWL.DatatypeProperty,
        )
    )

    print("AccessFlow Enterprise Ontology")
    print(f"RDF triples: {len(graph)}")
    print(f"OWL classes: {len(classes)}")
    print(f"Object properties: {len(object_properties)}")
    print(f"Datatype properties: {len(datatype_properties)}")
    print(f"Access rules: {len(queries.list_rules())}")

    context = ValidationContext.model_validate(
        {
            "employee_code": "EMP001",
            "employee_active": True,
            "employee_department": "platform_engineering",
            "employee_role": "software_engineer",
            "resource_code": "RES001",
            "resource_environment": "production",
            "resource_classification": "restricted",
            "resource_owner_department": "platform_engineering",
            "permission": "write",
            "duration_days": 5,
            "justification": "Investigate production service failures.",
        }
    )

    print("\nApplicable access rules")

    for rule in queries.applicable_rules(context):
        print(rule.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
