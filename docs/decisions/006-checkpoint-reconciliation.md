
# ADR 006: Persistent Human Approval and Checkpoint Reconciliation

## Status

Accepted for the simulated enterprise environment.

## Context

AccessFlow persists enterprise access requests,
agent evaluation reports and human approval tasks.

Human decisions may arrive after the original agent
execution has finished or after an application restart.

A durable execution mechanism is required to resume
the approval workflow without losing its state.

## Decision

The human approval stage is implemented as a separate
LangGraph workflow.

The evaluation agent remains responsible for request
interpretation, enterprise retrieval, policy retrieval
and ontology validation.

The approval graph interrupts execution until a trusted
human decision becomes available.

PostgreSQL stores the LangGraph checkpoint state.

## Source of Truth

Application database records are authoritative for
human approval decisions.

Checkpoint state is not an independent source of
authorization.

Resume decisions are derived from persisted workflow
status and approval task records.

The public API does not accept arbitrary LangGraph
resume commands.

## Windows Compatibility

The approval graph uses the synchronous PostgreSQL
checkpoint saver.

This avoids event loop compatibility issues between
asynchronous PostgreSQL operations and MCP subprocess
execution on Windows.

The existing asynchronous evaluation agent is retained.

## Concurrency

Checkpoint reconciliation acquires a workflow row lock
before inspecting the associated request and approval
tasks.

Concurrent reconciliation attempts for the same
workflow are serialized.

Completed checkpoints are validated rather than
resumed repeatedly.

## Recovery

Missing checkpoints can be reconstructed from trusted
business records.

If a human decision is committed before checkpoint
resumption, reconciliation can complete the graph later.

Interrupted evaluation runs can be marked as failed
after a conservative recovery threshold.

## Transaction Boundaries

Application records and LangGraph checkpoints are
written through separate database connections.

They are not committed as one atomic transaction.

Reconciliation handles missing or previously completed
checkpoints.

A mismatch between checkpoint state and business state
blocks further execution.

## Security Boundary

The approval graph does not create access grants.

An approved graph reaches the ready_for_revalidation
stage.

Final provisioning requires independent policy
validation, current enterprise facts and verification
of all required human approvals.

## Limitations

Recovery is initiated by an explicit reconciliation
command or a relevant application operation.

No continuously running recovery scheduler is included
at this stage.

The implementation uses short synchronous checkpoint
operations while holding workflow locks.

Production deployment would require bounded database
timeouts, operational monitoring and stronger recovery
coordination.
