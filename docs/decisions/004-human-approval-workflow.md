
# ADR 004: Human Approval Workflow

## Status

Accepted for the simulated enterprise environment.

## Context

AccessFlow evaluates employee access requests using an
agent workflow, enterprise records, retrieved policy
evidence and structured ontology rules.

An agent recommendation must not be treated as
authorization to grant access.

Human decisions must be attributable to authenticated
employees and remain available for subsequent audit.

## Decision

Approval tasks are persisted in PostgreSQL.

Each task represents a required approval role rather than
a permanently assigned employee.

The backend resolves approver eligibility using current
employee records and resource ownership information.

Every grant requires resource owner verification of
business justification and least privilege.

Additional security approvals are derived from the
validated policy requirements.

## Authorization Rules

- Inactive employees cannot approve requests.
- Requesters cannot approve their own requests.
- Resource owner approvals require a manager from the
  resource's owning department.
- Security approvals require a security administrator.
- Distinct approval roles require distinct employees.
- Unverified sponsorship relationships are not accepted.
- Every decision requires a recorded reason.

## Transaction Management

Approval decisions acquire a PostgreSQL row lock on the
workflow before locking the associated request and tasks.

The decision, request status, workflow status and audit
events are committed together.

Identical repeated decisions return the existing result
without generating duplicate approval audit events.

Conflicting repeated decisions are rejected.

## Approval Deadlines

Approval tasks initially have a 72-hour deadline.

Decisions received after the deadline are rejected.

Expiration processing is handled separately from the
approval decision operation.

## Failure Handling

When the required approval roles cannot be assigned to
distinct authorized employees, the workflow enters manual
review.

An agent failure or unresolved manual review outcome does
not create a grant.

A human rejection cancels the remaining pending tasks.

## Security Boundaries

The approval API does not accept an approver identity
from the request body.

The authenticated employee identity is obtained through
the existing authentication dependency.

Approval task generation is an internal operation that
uses a server-persisted evaluation report.

The language model cannot record approval decisions or
directly provision access.

## Limitations

Resource ownership is represented through department
membership and manager roles in the synthetic dataset.

Business sponsorship relationships are not yet modeled.

The current approval service does not implement a
production identity governance platform.

Workflow checkpoint reconciliation and final policy
revalidation are separate responsibilities.

Provisioning is restricted to simulation.
