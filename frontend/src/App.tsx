import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import "./App.css";

type Identity = {
  id: number;
  name: string;
  employee_code: string;
  account_role: string;
  department: string;
};
type Resource = {
  id: number;
  name: string;
  resource_code: string;
  environment: string;
  classification: string;
};
type RequestRow = {
  id: number;
  employee_id: number;
  resource_id: number;
  permission: string;
  duration_days: number;
  status: string;
  justification: string;
};
type Workflow = {
  id: string;
  request_id: number;
  status: string;
  model_name: string | null;
  report: Record<string, unknown> | null;
  failure_reason: string | null;
};
type Approval = {
  id: number;
  run_id: string;
  required_role: string;
  status: string;
};
type Grant = {
  id: number;
  run_id: string;
  request_id: number;
  resource_id: number;
  permission: string;
  status: string;
  expires_at: string;
  provisioning_mode: string;
};
type Audit = {
  id: number;
  event_type: string;
  actor: string;
  created_at: string;
  details: Record<string, unknown>;
};
const pages = [
  "Overview",
  "Requests",
  "Workflows",
  "Approvals",
  "Grants",
  "Audit",
  "Evaluation",
] as const;
type Page = (typeof pages)[number];
async function api<T>(path: string, token: string, body?: unknown): Promise<T> {
  const response = await fetch("/api/v1" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed (${response.status})`,
    );
  }
  return response.json() as Promise<T>;
}
function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {children}
    </section>
  );
}
function Status({ value }: { value: string }) {
  return (
    <span className={"status " + value}>{value.replaceAll("_", " ")}</span>
  );
}
function Json({ value }: { value: unknown }) {
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}
export default function App() {
  const [token, setToken] = useState(""),
    [me, setMe] = useState<Identity | null>(null),
    [page, setPage] = useState<Page>("Overview");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [notice, setNotice] = useState("");
  const [username, setUsername] = useState(""),
    [password, setPassword] = useState("");
  const [requests, setRequests] = useState<RequestRow[]>([]),
    [resources, setResources] = useState<Resource[]>([]),
    [approvals, setApprovals] = useState<Approval[]>([]),
    [grants, setGrants] = useState<Grant[]>([]);
  const [resource, setResource] = useState(""),
    [permission, setPermission] = useState("read"),
    [days, setDays] = useState(3),
    [justification, setJustification] = useState("");
  const [runId, setRunId] = useState(""),
    [workflow, setWorkflow] = useState<Workflow | null>(null),
    [auditId, setAuditId] = useState(""),
    [audit, setAudit] = useState<Audit[]>([]),
    [reason, setReason] = useState(""),
    [evaluation, setEvaluation] = useState<unknown>(null);
  const [loaded, setLoaded] = useState(false);
  async function refresh(t: string) {
    const [r, s, a, g] = await Promise.all([
      api<RequestRow[]>("/access-requests?limit=100", t),
      api<Resource[]>("/resources", t),
      api<Approval[]>("/approvals/pending", t),
      api<Grant[]>("/grants", t),
    ]);
    setRequests(r);
    setResources(s);
    setApprovals(a);
    setGrants(g);
    setLoaded(true);
  }
  useEffect(() => {
    if (!token) return;
    let active = true;
    setLoaded(false);
    Promise.all([
      api<RequestRow[]>("/access-requests?limit=100", token),
      api<Resource[]>("/resources", token),
      api<Approval[]>("/approvals/pending", token),
      api<Grant[]>("/grants", token),
    ])
      .then(([r, s, a, g]) => {
        if (active) {
          setRequests(r);
          setResources(s);
          setApprovals(a);
          setGrants(g);
          setLoaded(true);
        }
      })
      .catch((e) => {
        if (active) setError(String(e.message));
      });
    return () => {
      active = false;
    };
  }, [token]);
  async function action(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  function login(e: FormEvent) {
    e.preventDefault();
    void action(async () => {
      const response = await fetch("/api/v1/auth/token", {
        method: "POST",
        body: new URLSearchParams({ username, password }),
      });
      if (!response.ok)
        throw new Error(
          "Sign-in failed. Check credentials and backend availability.",
        );
      const data = (await response.json()) as { access_token: string };
      const identity = await api<Identity>("/auth/me", data.access_token);
      setPassword("");
      setMe(identity);
      setToken(data.access_token);
    });
  }
  function logout() {
    setToken("");
    setMe(null);
    setRequests([]);
    setResources([]);
    setApprovals([]);
    setGrants([]);
    setWorkflow(null);
    setRunId("");
    setAudit([]);
    setAuditId("");
    setReason("");
    setJustification("");
    setEvaluation(null);
    setError("");
    setNotice("");
    setPage("Overview");
    setLoaded(false);
  }
  const resourceName = (id: number) =>
    resources.find((r) => r.id === id)?.name ?? `Resource ${id}`;
  async function lookup(id: string) {
    const w = await api<Workflow>(
      "/workflows/" + encodeURIComponent(id),
      token,
    );
    setWorkflow(w);
    setRunId(w.id);
    setPage("Workflows");
  }
  if (!me)
    return (
      <main className="login">
        <form className="panel" onSubmit={login}>
          <div className="brand">AccessFlow</div>
          <h1>Sign in</h1>
          <p>Enterprise access governance · local simulation</p>
          <label>
            Employee code
            <input
              required
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </label>
          <label>
            Password
            <input
              required
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
      </main>
    );
  return (
    <div className="shell">
      <aside>
        <div className="brand">AccessFlow</div>
        <small>ACCESS GOVERNANCE</small>
        <nav>
          {pages.map((p) => (
            <button
              key={p}
              className={page === p ? "selected" : ""}
              onClick={() => setPage(p)}
            >
              {p}
            </button>
          ))}
        </nav>
        <div className="identity">
          {me.name}
          <small>
            {me.account_role} · {me.employee_code}
          </small>
          <button disabled={busy} onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <small>WORKSPACE / {page.toUpperCase()}</small>
            <h1>{page}</h1>
          </div>
          <button
            disabled={busy}
            onClick={() => void action(() => refresh(token))}
          >
            Refresh
          </button>
        </header>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="notice">
            {notice}
          </p>
        )}
        {busy && (
          <p role="status">
            Working… Agent execution may take up to three minutes.
          </p>
        )}
        {page === "Overview" && (
          <>
            <div className="metrics">
              {[
                ["Visible requests (up to 100)", requests.length],
                ["My pending approvals", approvals.length],
                [
                  "Visible active grants",
                  grants.filter(
                    (g) =>
                      g.status === "active" &&
                      Date.parse(g.expires_at) > Date.now(),
                  ).length,
                ],
              ].map(([label, n]) => (
                <section className="panel" key={label}>
                  <small>{label}</small>
                  <strong>{loaded ? n : "—"}</strong>
                </section>
              ))}
            </div>
            <Panel title="Recent requests">
              <div className="tablewrap">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Resource</th>
                      <th>Permission</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {requests.slice(0, 8).map((r) => (
                      <tr key={r.id}>
                        <td>#{r.id}</td>
                        <td>{resourceName(r.resource_id)}</td>
                        <td>{r.permission}</td>
                        <td>
                          <Status value={r.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {loaded && !requests.length && <p>No visible requests.</p>}
            </Panel>
          </>
        )}
        {page === "Requests" && (
          <>
            <Panel title="New access request">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void action(async () => {
                    const r = await api<RequestRow>("/access-requests", token, {
                      employee_id: me.id,
                      resource_id: Number(resource),
                      permission,
                      duration_days: days,
                      justification: justification.trim(),
                    });
                    setNotice(`Request #${r.id} created.`);
                    setJustification("");
                    await refresh(token);
                  });
                }}
              >
                <label>
                  Resource
                  <select
                    required
                    value={resource}
                    onChange={(e) => setResource(e.target.value)}
                  >
                    <option value="">Select resource</option>
                    {resources.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.resource_code} · {r.name} ({r.environment},{" "}
                        {r.classification})
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Permission
                  <select
                    value={permission}
                    onChange={(e) => setPermission(e.target.value)}
                  >
                    {["read", "write", "admin"].map((p) => (
                      <option key={p}>{p}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Duration (days)
                  <input
                    type="number"
                    min={1}
                    max={90}
                    required
                    value={days}
                    onChange={(e) => setDays(Number(e.target.value))}
                  />
                </label>
                <label>
                  Business justification
                  <textarea
                    required
                    minLength={10}
                    maxLength={2000}
                    value={justification}
                    onChange={(e) => setJustification(e.target.value)}
                  />
                </label>
                <button disabled={busy}>Submit request</button>
              </form>
            </Panel>
            <Panel title="Visible requests">
              {requests.map((r) => (
                <article key={r.id}>
                  <b>
                    #{r.id} · {resourceName(r.resource_id)}
                  </b>{" "}
                  <Status value={r.status} />
                  <p>
                    {r.permission} · {r.duration_days} days · {r.justification}
                  </p>
                  <div className="actions">
                    {r.status === "submitted" && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          void action(async () => {
                            const w = await api<Workflow>(
                              "/workflows/start",
                              token,
                              { request_id: r.id },
                            );
                            setWorkflow(w);
                            setRunId(w.id);
                            setPage("Workflows");
                            await refresh(token);
                          })
                        }
                      >
                        Start workflow
                      </button>
                    )}
                    <button
                      disabled={busy}
                      onClick={() =>
                        void action(async () => {
                          setAuditId(String(r.id));
                          setAudit(
                            await api<Audit[]>(
                              `/access-requests/${r.id}/audit`,
                              token,
                            ),
                          );
                          setPage("Audit");
                        })
                      }
                    >
                      Audit
                    </button>
                  </div>
                </article>
              ))}
            </Panel>
          </>
        )}
        {page === "Workflows" && (
          <>
            <Panel title="Find workflow">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void action(() => lookup(runId.trim()));
                }}
              >
                <label>
                  Workflow UUID
                  <input
                    required
                    minLength={36}
                    maxLength={36}
                    value={runId}
                    onChange={(e) => setRunId(e.target.value)}
                  />
                </label>
                <button disabled={busy}>Load workflow</button>
              </form>
            </Panel>
            {workflow && (
              <Panel title={`Request #${workflow.request_id}`}>
                <Status value={workflow.status} />
                <p className="uuid">{workflow.id}</p>
                <p>Model: {workflow.model_name ?? "Not recorded"}</p>
                {workflow.failure_reason && <p>{workflow.failure_reason}</p>}
                {me.account_role === "security_admin" &&
                  workflow.status === "approved" && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        void action(async () => {
                          if (!window.confirm("Create simulated access grant?"))
                            return;
                          const g = await api<Grant>(
                            "/grants/provision/" + workflow.id,
                            token,
                            {},
                          );
                          setNotice(`Simulated grant #${g.id} created.`);
                          await lookup(workflow.id);
                          await refresh(token);
                        })
                      }
                    >
                      Provision simulated access
                    </button>
                  )}
                <h3>Agent report and policy evidence</h3>
                <Json value={workflow.report} />
              </Panel>
            )}
          </>
        )}
        {page === "Approvals" && (
          <Panel title="My pending approval tasks">
            <label>
              Decision reason
              <textarea
                minLength={10}
                maxLength={2000}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
            {approvals.map((a) => (
              <article key={a.id}>
                <b>
                  Task #{a.id} · {a.required_role}
                </b>
                <p className="uuid">{a.run_id}</p>
                <div className="actions">
                  <button
                    disabled={busy}
                    onClick={() => void action(() => lookup(a.run_id))}
                  >
                    Inspect workflow
                  </button>
                  {["approve", "reject"].map((d) => (
                    <button
                      key={d}
                      disabled={busy || reason.trim().length < 10}
                      onClick={() =>
                        void action(async () => {
                          if (!window.confirm(`${d} task #${a.id}?`)) return;
                          await api(`/approvals/${a.id}/decision`, token, {
                            decision: d,
                            reason: reason.trim(),
                          });
                          setReason("");
                          setNotice("Decision recorded.");
                          await refresh(token);
                        })
                      }
                    >
                      {d}
                    </button>
                  ))}
                </div>
              </article>
            ))}
            {loaded && !approvals.length && (
              <p>No pending tasks assigned to you.</p>
            )}
          </Panel>
        )}
        {page === "Grants" && (
          <Panel title="Visible access grants">
            {me.account_role === "security_admin" && (
              <label>
                Revocation reason
                <textarea
                  value={reason}
                  maxLength={2000}
                  onChange={(e) => setReason(e.target.value)}
                />
              </label>
            )}
            {grants.map((g) => (
              <article key={g.id}>
                <b>
                  Grant #{g.id} · {resourceName(g.resource_id)}
                </b>{" "}
                <Status value={g.status} />
                <p>
                  {g.permission} · {g.provisioning_mode} · Expires{" "}
                  {new Date(g.expires_at).toLocaleString()}
                </p>
                {me.account_role === "security_admin" &&
                  g.status === "active" && (
                    <button
                      disabled={busy || reason.trim().length < 10}
                      onClick={() =>
                        void action(async () => {
                          if (!window.confirm(`Revoke grant #${g.id}?`)) return;
                          await api(`/grants/${g.id}/revoke`, token, {
                            reason: reason.trim(),
                          });
                          setReason("");
                          await refresh(token);
                        })
                      }
                    >
                      Revoke
                    </button>
                  )}
              </article>
            ))}
            {loaded && !grants.length && <p>No visible grants.</p>}
          </Panel>
        )}
        {page === "Audit" && (
          <Panel title="Request audit trail">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void action(async () =>
                  setAudit(
                    await api<Audit[]>(
                      `/access-requests/${Number(auditId)}/audit`,
                      token,
                    ),
                  ),
                );
              }}
            >
              <label>
                Request ID
                <input
                  required
                  type="number"
                  min={1}
                  value={auditId}
                  onChange={(e) => setAuditId(e.target.value)}
                />
              </label>
              <button disabled={busy}>Load audit</button>
            </form>
            {audit.map((a) => (
              <article key={a.id}>
                <b>{a.event_type}</b>
                <p>
                  {a.actor} · {new Date(a.created_at).toLocaleString()}
                </p>
                <Json value={a.details} />
              </article>
            ))}
          </Panel>
        )}
        {page === "Evaluation" && (
          <Panel title="Local evaluation report">
            <p>
              Import a results.json generated by the evaluation CLI. Reports
              remain in this browser session and are not uploaded.
            </p>
            <input
              type="file"
              accept=".json,application/json"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f)
                  void action(async () => {
                    if (f.size > 10_000_000)
                      throw new Error("Report exceeds 10 MB.");
                    setEvaluation(JSON.parse(await f.text()) as unknown);
                  });
              }}
            />
            {evaluation !== null && <Json value={evaluation} />}
          </Panel>
        )}
      </main>
    </div>
  );
}
