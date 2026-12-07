# AccessFlow

Policy-aware enterprise access governance with LangGraph, MCP, retrieval-augmented generation and semantic policy validation.

AccessFlow is a local engineering prototype for evaluating temporary access requests, collecting human approvals and recording simulated access grants. It separates language-model interpretation from authorization decisions: the model interprets business justifications, while deterministic rules and authorized human reviewers control the lifecycle. No real infrastructure permissions are modified.

## Architecture

```mermaid
flowchart TD
    UI[React and TypeScript] --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> G[LangGraph evaluation]
    G --> L[Groq structured interpretation]
    G --> M[MCP client and stdio server]
    M --> E[Enterprise read API]
    E --> DB
    G --> R[Chroma policy retrieval]
    G --> O[RDFLib and SPARQL validation]
    G --> A[Human approval service]
    A --> C[(PostgreSQL checkpoints)]
    A --> P[Provisioning revalidation]
    P --> DB
```

## Capabilities

- Employee authentication with JWT and Argon2 password hashing; employee, manager and security administrator authorization.
- Three MCP tools for employee, resource and access-request lookup, with service credentials, bounded retries and structured failures.
- Eight synthetic policy documents, section-based or fixed chunking, embedding comparison and metadata-filtered vector retrieval.
- Nine semantic access rules represented in RDF, queried with SPARQL and checked for consistency.
- Persistent evaluation reports, human approval tasks, checkpoint reconciliation, simulated provisioning, revocation and command-driven expiration.
- React workspace for requests, approvals, workflow lookup, grants, audit history and local evaluation report import.

## Agent execution

```mermaid
flowchart TD
    S[Start] --> I[Interpret request]
    I --> E[Retrieve enterprise context]
    E --> R[Retrieve policy evidence]
    R --> V[Validate enterprise policy]
    I -->|Failure| F[Failed]
    E -->|Failure| F
    R -->|Failure| F
    V -->|Failure| F
    V -->|Violation| D[Denied]
    V -->|Missing information or evidence| M[Manual review]
    V -->|Required roles| A[Approval required]
    V -->|Otherwise eligible| Q[Eligible]
    F --> Z[Generate report]
    D --> Z
    M --> Z
    A --> Z
    Q --> Z
```

The state carries request identity, interpretation, enterprise records, evidence, validation, failure information and completed nodes. The interpreter receives structured resource code, permission, duration and untrusted justification. It cannot grant access. Enterprise tool results are checked against the request before validation. Missing policy evidence triggers additional policy-filtered retrieval where supported. Failures are classified by agent, tool or data source. Reports retain policy citations and explicitly indicate that evaluation has not provisioned access.

## MCP tool contracts

| Tool | Input | Returned information |
|---|---|---|
| `lookup_employee` | Employee code | Department, role, account role, active status |
| `lookup_resource` | Resource code | Name, environment, classification, owner department |
| `lookup_access_request` | Request ID | Employee/resource codes, permission, duration, status |

The stdio MCP server delegates to an HTTP enterprise client. Client-credential tokens use a separate audience and read scope from employee tokens. Tool results include success, data or error, attempts and duration. Transient failures can be retried; permanent failures are not blindly retried.

## Knowledge and policy model

Markdown policy documents live in `data/policies`. Ingestion preserves policy IDs, versions, sources and section metadata. Chroma collections are separated by embedding and chunk configuration. The retrieval experiment compares embedding models, chunking strategies and top-k values; its recorded outputs are under `experiments/results`.

RDF/Turtle files under `data/ontology` represent enterprise concepts and access rules. The validator combines applicable rules, takes the strictest duration limit and unions required approval roles. Examples include production write access limited to seven days and production administrator access limited to one day. Inactive identities are denied; contractor and emergency scenarios may require manual review. The ontology is a deliberately scoped rule model, not a general-purpose OWL reasoner.

## Persistent approval and grant lifecycle

```mermaid
flowchart TD
    S[Submitted] --> E[Evaluating]
    E -->|Denied| D[Rejected]
    E -->|Failure| F[Failed]
    E -->|Unresolved| M[Manual review]
    E -->|Eligible or approval required| P[Pending human approval]
    P -->|Reject| D
    P -->|Deadline| X[Expired]
    P -->|All approvals| A[Approved]
    A --> R[Revalidate request, policy and approvers]
    R -->|Conflict| B[Block provisioning]
    R -->|Valid| G[Simulated grant]
    G --> H[Revoked or expired]
```

Even an eligible evaluation requires a human resource-owner approval before provisioning. Additional policy roles are preserved. The approval service enforces role authorization, distinct approvers and no self-approval. A separate LangGraph approval graph interrupts and resumes using PostgreSQL checkpoints. Reconciliation supports recovery of missing checkpoints and stale evaluations.

Provisioning is restricted to security administrators. It checks request snapshots, policy fingerprints, approval coverage, current policy validation and checkpoint state. Database constraints and row locks protect key lifecycle transitions. Audit events record changes. Revocation and expiration terminate simulated grants; they do not change external systems.

## Evaluation results

Recorded local benchmark snapshot (40 synthetic cases per run):

| Metric | Offline | GPT-OSS 120B hybrid | GPT-OSS 20B hybrid |
|---|---:|---:|---:|
| Passed | 40/40 | 11/40 | 12/40 |
| Outcome accuracy | 100% | 27.5% | 30% |
| Mean evidence recall | 97.24% | 97.16% | 97.16% |
| P95 latency | 174 ms | 4,538 ms | 5,051 ms |
| Failure outcome rate | 12.5% | 15% | 15% |

Offline tests use deterministic interpretation, tool and retrieval fixtures. Hybrid runs replace most interpretations with a live Groq model while retaining simulated tools and retrieval. These results are not end-to-end production accuracy or live vector-search recall. Failure outcomes include intentionally injected failures. Most hybrid mismatches were manual-review outcomes; the generic benchmark justification may be insufficient for privileged operations. This is a hypothesis, not a verified root cause. The original benchmark is retained rather than relabeled to inflate scores.

The evaluator checks outcomes, approval roles, duration limits, failure codes, evidence completeness and absence of provisioning. It supports dataset-fingerprinted baseline comparisons and exports JSON, CSV and Markdown.

## Native local setup (Windows PowerShell)

Prerequisites: Python 3.14, Node.js 24, PostgreSQL and a Groq API key for live interpretation. The recorded environment used Python 3.14.3 and Node 24.14.0. Create a local PostgreSQL database and a dedicated owner account using pgAdmin or psql. Do not use the PostgreSQL superuser as the application account.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env`: set `DATABASE_URL` to the dedicated database connection, set independent random `JWT_SECRET` and `ENTERPRISE_CLIENT_SECRET` values, and set `GROQ_API_KEY` for live runs. Never commit `.env`. Keep the enterprise base URL pointing to the local API.

```powershell
python -m alembic upgrade head
python -m scripts.seed_data
python -m scripts.seed_credentials
python -m scripts.setup_checkpoints
python -m scripts.ingest_policies
```

Choose a local demonstration password of at least 12 characters when prompted. Copy the ingestion report's `collection` value into `AGENT_RAG_COLLECTION` in `.env`; ensure `AGENT_EMBEDDING_MODEL` matches the ingestion model and `AGENT_RAG_DIRECTORY` matches the vector directory.

Start the API:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Swagger documentation is at http://127.0.0.1:8000/docs. Vite proxies `/api` to FastAPI during development; a production reverse proxy is not included.

## Demonstration

Sign in as EMP001 using the password selected during seeding. Submit a three-day read request for RES002 (Development API Gateway), with a specific business purpose and read-only scope. Start the workflow and inspect its actual report. If pending approval, sign in as EMP004 and approve with a reason. Sign in as EMP006, load the workflow UUID and provision simulated access if approved. Inspect the grant and request audit history. A manual-review or failed outcome must not be bypassed.

## API reference

All paths below are relative to `/api/v1`. See Swagger for request schemas and authorization requirements.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health metadata |
| POST | `/auth/token` | Employee token |
| GET | `/auth/me` | Current identity |
| GET | `/employees`, `/resources` | Directory views |
| GET, POST | `/access-requests` | List or submit requests |
| GET | `/access-requests/{request_id}` | Request details |
| GET | `/access-requests/{request_id}/audit` | Audit trail |
| POST | `/enterprise/token` | Service token |
| POST | `/knowledge/search` | Policy search |
| GET | `/policy/rules`, `/policy/validate/{request_id}` | Semantic policy validation |
| POST | `/agent/evaluate/{request_id}` | Nonpersistent evaluation |
| POST | `/workflows/start` | Persistent workflow |
| GET | `/workflows/{run_id}` | Workflow lookup |
| GET | `/approvals/pending` | Pending approvals |
| POST | `/approvals/{task_id}/decision` | Human decision |
| POST | `/grants/provision/{run_id}` | Simulated provisioning |
| GET | `/grants`, `/grants/{grant_id}` | Grant views |
| POST | `/grants/{grant_id}/revoke` | Revoke grant |

## Testing and continuous integration

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy app mcp_server
python -m pytest
python -m scripts.evaluate_agent
```

The recorded source snapshot collected 360 pytest cases. Collection is not a passing-test count. Live database and MCP tests are opt-in; initialize a disposable database before enabling workflow/provisioning tests. MCP live tests additionally require the local API. Never run expiration lifecycle tests against a database containing important grants.

```powershell
python -m scripts.evaluate_agent --model openai/gpt-oss-120b --output reports/model-comparison/gpt-oss-120b
python -m scripts.evaluate_agent --model openai/gpt-oss-20b --output reports/model-comparison/gpt-oss-20b
```

Live evaluations consume API quota and may exit nonzero when cases fail. Reports are local generated artifacts. The GitHub Actions configuration runs backend quality checks, offline tests, golden evaluation and frontend lint/build. The hosted pipeline has not yet been verified. `scripts/verify_project.ps1` provides local checks including migration consistency.

## Repository layout

```text
app/                 API, services, agents, security, knowledge and evaluation
mcp_server/          MCP server and tools
data/                Synthetic policies, ontology and golden datasets
tests/               Unit, integration and regression tests
scripts/             Initialization, evaluation and lifecycle maintenance
experiments/         Retrieval comparison and recorded results
migrations/          Alembic migrations
frontend/            React and TypeScript workspace
docs/decisions/       Architectural decision records
.github/workflows/   Continuous integration configuration
```

## Design decisions and development context

The project uses explicit tool contracts rather than giving an LLM unrestricted database access. Policy retrieval provides explanatory evidence; semantic rules provide deterministic constraints. Human approvals and provisioning are separate from evaluation. PostgreSQL persists business state and graph checkpoints, with reconciliation for cross-store inconsistencies. The implementation was developed in stages: database and identity, MCP, retrieval, ontology, agent graph, persistent approvals, evaluation, frontend and CI. Detailed decisions are retained in `docs/decisions`.

## Limitations and next steps

- All enterprise data and grants are synthetic; no external IAM system is integrated.
- Hybrid model pass rates are low; improve justification fixtures and investigate missing-information decisions with a separate benchmark.
- Manual-review cases lack a complete resolution workflow; workflow history requires UUID lookup.
- Expiration and recovery are command-driven, not continuously scheduled. Database and graph checkpoint writes are not a single atomic transaction.
- Policy/index freshness, concurrency and crash recovery need further hardening before real deployment.
- Frontend uses native Fetch, CSS and JSON report views; automated browser tests and production hosting are not included.
- Local test collection and benchmark results are recorded, but hosted CI and production security have not been independently validated.
