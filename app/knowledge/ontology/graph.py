from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace

from app.core.config import get_settings

AF = Namespace("https://accessflow.example/ontology#")


def load_ontology(directory: Path) -> Graph:
    required_files = (
        "enterprise.ttl",
        "access_rules.ttl",
    )

    graph = Graph()
    graph.bind("af", AF)

    for filename in required_files:
        path = directory / filename

        if not path.is_file():
            raise FileNotFoundError(f"Ontology file not found: {path}")

        graph.parse(
            path,
            format="turtle",
        )

    if len(graph) == 0:
        raise ValueError("Enterprise ontology is empty.")

    return graph


@lru_cache(maxsize=1)
def get_ontology() -> Graph:
    settings = get_settings()

    return load_ontology(Path(settings.ontology_directory))
