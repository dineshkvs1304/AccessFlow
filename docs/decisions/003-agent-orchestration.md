
# ADR-003: Controlled Agent Orchestration with LangGraph

## Status

Accepted

## Context

AccessFlow contains separate enterprise data integrations,
policy retrieval services and deterministic validation logic.

The application requires a controlled execution workflow
that coordinates these components while preserving
authorization boundaries and policy restrictions.

## Decision

LangGraph is used to implement the access request
evaluation workflow.

The workflow uses typed state, explicit processing nodes
and conditional routing.

The LLM is responsible for interpreting business
justifications and generating retrieval queries.

It is not responsible for granting access or modifying
authoritative enterprise facts.

## Workflow phases

1. Interpret the request.
2. Retrieve enterprise context through MCP.
3. Retrieve supporting policy evidence.
4. Evaluate applicable ontology rules.
5. Route the resulting decision.
6. Generate a structured report.

## State management

The agent state contains the original authorized request,
structured interpretation, enterprise records, retrieved
policy evidence, validation results and execution history.

Each node returns the fields it updates.

The current workflow uses in-memory execution state.

Persistent checkpoints and resumable approval workflows
will be introduced separately.

## Model integration

The initial implementation uses Groq through LangChain.

The provider and model identifier are configurable.

Structured responses are validated using Pydantic.

The interpreter is exposed through a protocol so that
alternative implementations can be introduced without
changing the graph topology.

## Security boundaries

The application authorizes the persisted access request
before executing the agent.

Enterprise records are retrieved through authenticated
MCP tools.

Returned records must match the original request.

User-provided justification is treated as untrusted data.

The deterministic ontology validator has final authority
over modeled mandatory policy restrictions.

No LLM-generated recommendation can override a denial.

## Policy evidence

Semantic retrieval provides supporting policy documents.

The agent compares retrieved policy identifiers with
the applicable policy identifiers returned by validation.

Missing evidence requires manual review.

This check measures document identifier coverage and
does not prove that every retrieved passage is relevant.

## Failure handling

Failures are classified into three categories:

- Agent failures
- Tool failures
- Data failures

A failed processing node routes the workflow to a
failure report.

The agent does not provision access after a failure.

Tool-specific retry behavior remains inside the existing
enterprise integration layer.

## Testing

External LLM and MCP dependencies are replaced with
controlled implementations during unit testing.

The actual LangGraph workflow and deterministic policy
validator are retained.

Tests cover policy decisions, authorization boundaries,
failure classification, missing evidence and execution
trace generation.

## Alternatives considered

### Unrestricted autonomous agent

Rejected because access governance requires predictable
authorization and policy enforcement.

### LLM-only decision making

Rejected because model output cannot reliably enforce
mandatory enterprise restrictions.

### Single sequential function

Possible for the initial workflow, but explicit graph
nodes provide clearer routing and extension points for
human approval and checkpointing.

## Known limitations

The current agent performs evaluation only.

It does not create approval tasks, provision access or
persist workflow checkpoints.

The current execution endpoint permits repeated
evaluation of submitted requests.

Production use would require rate limiting, concurrency
controls, durable execution records and stronger
service-level authorization.

The LLM provider receives synthetic request
justifications. Real enterprise data would require
an approved data handling and retention policy.

## Consequences

The architecture provides a controlled agent workflow
with explicit execution phases and failure boundaries.

Additional workflow phases can be introduced without
delegating policy enforcement to the language model.
