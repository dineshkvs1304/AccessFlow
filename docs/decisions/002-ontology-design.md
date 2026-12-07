
# ADR-002: Enterprise Ontology and Deterministic Validation

## Status

Accepted

## Context

AccessFlow evaluates enterprise access requests using
identity records, resource metadata, organizational policies
and approval requirements.

Semantic retrieval provides useful policy evidence, but
retrieval relevance is not sufficient to enforce mandatory
access restrictions.

The system therefore requires an explicit representation
of enterprise concepts and applicable policy relationships.

## Decision

AccessFlow uses RDFLib to load an OWL/RDF vocabulary and
enterprise access rules expressed in Turtle.

SPARQL queries identify applicable rules using the resource
environment, classification, requested permission and
requester context.

The ontology contains enterprise classes, object properties,
datatype properties and named individuals.

## Knowledge representation

The ontology models employees, contractors, departments,
resources, access requests, permissions, environments,
data classifications, approval authorities and access rules.

Operational employee and resource records remain in
PostgreSQL.

The ontology does not maintain a second authoritative
copy of mutable enterprise records.

## Rule resolution

Applicable rules are evaluated together.

Approval requirements are combined and deduplicated.

When multiple duration restrictions apply, the smallest
permitted duration takes precedence.

A mandatory policy violation takes precedence over a
manual review requirement.

An eligible result is not an approval or provisioning
authorization.

## SPARQL execution

SPARQL queries use initial bindings for request context.

The application does not construct query strings from
untrusted user input.

The query engine retrieves applicable semantic rules,
duration limits and required approval authorities.

## Consistency checks

The application validates required rule presence,
policy identifiers, duration values, boolean attributes
and relationship targets.

These checks are application-level constraints rather
than complete OWL logical reasoning.

## Security boundary

Employee activity status and resource classification
are retrieved from trusted enterprise records.

Clients cannot provide arbitrary resource classifications
or employee eligibility flags to the persisted request
validation endpoint.

The policy service enforces request visibility before
returning validation results.

Policy evaluation does not modify request status or
provision access.

## Relationship with RAG

RAG provides supporting policy explanations and source
citations.

The ontology provides structured rule relationships.

Deterministic Python validation enforces the modeled
restrictions.

The future agent will coordinate these components without
being able to override mandatory policy violations.

## Alternatives considered

### Hard-coded rules only

Simple to implement, but less suitable for inspecting
semantic relationships and demonstrating SPARQL-based
knowledge retrieval.

### RAG-only validation

Rejected because semantic retrieval cannot guarantee
that every mandatory restriction is retrieved.

### Dedicated graph database

Deferred because the current ontology is small and does
not require a separate database service.

## Known limitations

The ontology represents synthetic enterprise policies.

No independent domain expert has reviewed the policy
interpretation.

The current consistency checker is not a complete OWL
reasoner.

Contractor sponsorship, contract expiration, business
justification and least privilege require additional
verification.

Emergency context is supported by the validation engine
but is not yet persisted in the access request database.

The ontology models approval roles, not the final
authorized approver identities.

Ontology and Markdown policy updates must be coordinated
to prevent inconsistent rule definitions.

## Consequences

The architecture introduces a separate semantic layer
that requires versioning and consistency checks.

In return, AccessFlow can resolve policy relationships,
explain applicable restrictions and evaluate mandatory
rules independently of LLM-generated recommendations.
