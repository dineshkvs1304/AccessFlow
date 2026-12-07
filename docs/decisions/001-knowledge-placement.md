
# ADR-001: Knowledge Placement in AccessFlow

## Status

Accepted

## Context

AccessFlow evaluates enterprise access requests using employee
identity, resource metadata, organizational policies and approval
requirements.

These knowledge types have different consistency, security and
retrieval requirements. Storing all information in a vector
database would make mandatory authorization decisions dependent
on probabilistic retrieval.

## Decision

AccessFlow separates operational data, policy evidence, semantic
relationships and authorization logic.

| Knowledge type | Storage or execution layer |
| --- | --- |
| Employee identity | PostgreSQL through MCP |
| Resource metadata | PostgreSQL through MCP |
| Access request state | PostgreSQL |
| Policy explanations | RAG and ChromaDB |
| Semantic relationships | RDF/OWL ontology |
| Mandatory access restrictions | Deterministic validation |
| Approval decisions | PostgreSQL |
| Agent behavior | Versioned prompts |

## Retrieval design

Enterprise policy documents are stored as versioned Markdown
files. The ingestion pipeline validates metadata, generates
deterministic chunk identifiers and indexes normalized embeddings
in persistent ChromaDB collections.

Collections are separated by embedding model and chunking
configuration to prevent incompatible vectors from being mixed.

Both fixed-size and section-aware chunking are evaluated using
the same policy corpus and retrieval queries.

## Embedding evaluation

The evaluation harness compares MiniLM-L6-v2 and BGE-small-en-v1.5
using policy-level recall, precision, mean reciprocal rank,
hit rate and retrieval latency.

Duplicate policy identifiers are removed before calculating
policy-level relevance metrics.

The initial dataset contains twenty manually specified
retrieval queries covering identity, production access,
data classification, approvals, contractors, emergency access
and audit requirements.

Experiment results are development-set measurements and should
not be interpreted as production accuracy.

## Security boundary

Retrieved policy text is evidence, not an authorization decision.

An access request cannot be approved solely because a retrieved
document appears to permit it.

Identity status, mandatory approval requirements and access
restrictions must be evaluated through deterministic controls.

Human approval decisions remain separate from automated
recommendations.

## Alternatives considered

### Store all policies in prompts

Rejected because prompt size increases with the policy corpus,
policy updates become harder to manage and source traceability
is reduced.

### Store all knowledge in the vector database

Rejected because identity state and authorization requirements
need stronger consistency and deterministic validation.

### Use only relational queries

Rejected as the sole knowledge retrieval approach because
semantic search is useful for matching natural-language
questions to relevant policy explanations.

## Consequences

The architecture introduces multiple knowledge components
that must be maintained consistently.

In return, policy evidence can be retrieved independently of
authorization enforcement, and retrieval quality can be
evaluated without granting access to enterprise resources.

## Known limitations

The current policy corpus is synthetic and small.

The initial evaluation dataset is not independently reviewed
by enterprise domain experts.

Policy-level relevance does not guarantee that every retrieved
chunk contains the precise rule required to answer a question.

Future evaluation should include section-level relevance labels,
unanswerable queries and a separate held-out dataset.
