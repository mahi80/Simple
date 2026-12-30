"use client";

import { useCallback, useEffect, useState } from "react";

type Overview = {
  tenant_id: string;
  records_total: number;
  outbox: { pending: number; processing: number; published: number; total_attempts: number };
  recent_errors: { event_id: string; topic: string; attempts: number; message: string; created_at: string | null }[];
  checkpoints: { connector: string; updated_at: string | null }[];
};
type Connector = { name?: string; status?: string; detail?: string; [key: string]: unknown };
type GlueRun = { run_id: string; state: string; started_at: string | null; completed_at: string | null; execution_seconds: number | null; error_message: string | null };
type GlueStage = { configured: boolean; job_name: string | null; error?: string; runs: GlueRun[] };
type GlueStatus = { region: string; stages: { silver: GlueStage; gold: GlueStage } };
type DependencyStatus = { checked_at: string; dependencies: Record<string, { status: string; detail: string }> };

const number = (value?: number) => new Intl.NumberFormat().format(value ?? 0);
const timestamp = (value?: string | null) => value ? new Date(value).toLocaleString() : "—";

function statusTone(value?: string) {
  const status = (value ?? "unknown").toLowerCase();
  if (["ok", "healthy", "connected", "ready", "success", "succeeded"].includes(status)) return "good";
  if (["error", "failed", "unhealthy"].includes(status)) return "bad";
  return "neutral";
}

export default function Dashboard() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [connectors, setConnectors] = useState<Connector[]>([]);
  const [glue, setGlue] = useState<GlueStatus | null>(null);
  const [dependencies, setDependencies] = useState<DependencyStatus | null>(null);
  const [error, setError] = useState("");
  const [updated, setUpdated] = useState<Date | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const [overviewResponse, connectorResponse, glueResponse, dependencyResponse] = await Promise.all([
        fetch("/api/ops/overview", { cache: "no-store" }),
        fetch("/api/ops/connectors", { cache: "no-store" }),
        fetch("/api/ops/glue", { cache: "no-store" }),
        fetch("/api/ops/dependencies", { cache: "no-store" }),
      ]);
      if (!overviewResponse.ok) throw new Error((await overviewResponse.json()).detail ?? "Metrics request failed");
      if (!connectorResponse.ok) throw new Error((await connectorResponse.json()).detail ?? "Connector request failed");
      if (!glueResponse.ok) throw new Error((await glueResponse.json()).detail ?? "Glue telemetry request failed");
      if (!dependencyResponse.ok) throw new Error((await dependencyResponse.json()).detail ?? "Dependency telemetry request failed");
      const [overviewData, connectorData, glueData, dependencyData] = await Promise.all([
        overviewResponse.json(), connectorResponse.json(), glueResponse.json(), dependencyResponse.json(),
      ]);
      setOverview(overviewData);
      setConnectors(connectorData.connectors ?? []);
      setGlue(glueData);
      setDependencies(dependencyData);
      setError("");
      setUpdated(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load platform telemetry");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const outbox = overview?.outbox;
  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand"><span className="brand-mark">EI</span><div><strong>Enterprise Intelligence</strong><small>Platform operations</small></div></div>
        <div className="top-actions"><span className="live-dot" /> <span>Auto-refresh · 15 sec</span><button onClick={() => { setLoading(true); void refresh(); }}>Refresh</button></div>
      </header>

      <section className="hero">
        <div><p className="eyebrow">OPERATIONS CENTER / OVERVIEW</p><h1>Platform pulse</h1><p className="sub">A live view of ingestion, event delivery and connector health.</p></div>
        <div className="meta"><span>Tenant</span><strong>{overview?.tenant_id ?? "Loading…"}</strong><span>Last updated {updated ? updated.toLocaleTimeString() : "—"}</span></div>
      </section>

      {error && <div className="alert"><strong>Telemetry unavailable</strong><span>{error}</span></div>}

      <section className="metrics">
        <article className="metric-card"><span className="metric-label">Indexed records</span><strong>{loading && !overview ? "—" : number(overview?.records_total)}</strong><small>PostgreSQL tenant records</small></article>
        <article className="metric-card"><span className="metric-label">Outbox pending</span><strong>{number(outbox?.pending)}</strong><small>Awaiting Kafka publication</small></article>
        <article className="metric-card"><span className="metric-label">In flight</span><strong>{number(outbox?.processing)}</strong><small>Currently leased by workers</small></article>
        <article className="metric-card"><span className="metric-label">Published events</span><strong>{number(outbox?.published)}</strong><small>Broker acknowledged</small></article>
      </section>

      <section className="panel dependency-panel">
        <div className="panel-heading"><div><p className="eyebrow">FOUNDATION SERVICES</p><h2>Dependency health</h2></div><span className="count">Live connectivity checks</span></div>
        <div className="dependency-grid">
          {Object.entries(dependencies?.dependencies ?? {}).map(([name, item]) => (
            <div className="dependency" key={name}>
              <div><strong>{name}</strong><small>{item.detail}</small></div>
              <span className={`pill ${statusTone(item.status)}`}>{item.status}</span>
            </div>
          ))}
          {!dependencies && <p className="empty">Dependency checks are loading.</p>}
        </div>
        <p className="note">Checks perform bounded, read-only connectivity probes for PostgreSQL, Neo4j, OpenSearch, Kafka topic metadata and S3-compatible bucket access. Storage object counts and byte totals are deliberately not inferred from a connectivity probe.</p>
      </section>

      <section className="grid-two">
        <article className="panel">
          <div className="panel-heading"><div><p className="eyebrow">CONNECTIVITY</p><h2>Source connectors</h2></div><span className="count">{connectors.length} configured</span></div>
          {connectors.length === 0 ? <p className="empty">No connector status returned yet.</p> : <div className="connector-list">{connectors.map((connector, index) => {
            const state = String(connector.status ?? "unknown");
            return <div className="connector" key={String(connector.name ?? index)}><div className="connector-icon">{String(connector.name ?? "C").slice(0, 1).toUpperCase()}</div><div className="connector-info"><strong>{String(connector.name ?? "Connector")}</strong><small>{String(connector.detail ?? "Health check")}</small></div><span className={`pill ${statusTone(state)}`}>{state}</span></div>;
          })}</div>}
        </article>
        <article className="panel">
          <div className="panel-heading"><div><p className="eyebrow">PIPELINE</p><h2>Data lake stages</h2></div><span className="pill neutral">AWS Glue · {glue?.region ?? "—"}</span></div>
          <div className="stage-list">
            <div className="stage"><span className="stage-index">01</span><div><strong>Raw landing</strong><small>S3 / MinIO connectivity is checked above</small></div><span className="stage-state">Not measured</span></div>
            {(["silver", "gold"] as const).map((key, index) => {
              const item = glue?.stages[key];
              const latest = item?.runs?.[0];
              const state = !item?.configured ? "Not configured" : item.error ? "Unavailable" : latest?.state ?? "No runs";
              return <div className="stage" key={key}><span className="stage-index">0{index + 2}</span><div><strong>{key === "silver" ? "Silver transformation" : "Gold aggregation"}</strong><small>{item?.job_name ?? "Set Glue job name to enable telemetry"}{latest?.execution_seconds != null ? ` · ${latest.execution_seconds}s` : ""}</small></div><span className={`pill ${statusTone(state)}`}>{state}</span></div>;
            })}
          </div>
          <p className="note">Glue run state is fetched from AWS when job names are configured. Raw object and partition counts remain unmeasured.</p>
        </article>
      </section>

      <section className="grid-two lower">
        <article className="panel">
          <div className="panel-heading"><div><p className="eyebrow">DURABLE DELIVERY</p><h2>Outbox activity</h2></div><span className="count">{number(outbox?.total_attempts)} total attempts</span></div>
          <div className="bar-row"><span>Published</span><div className="bar"><i style={{ width: `${outbox?.published ? Math.max(3, outbox.published / Math.max(1, (outbox.pending + outbox.processing + outbox.published)) * 100) : 0}%` }} /></div><strong>{number(outbox?.published)}</strong></div>
          <div className="bar-row"><span>Pending</span><div className="bar pending"><i style={{ width: `${outbox?.pending ? Math.max(3, outbox.pending / Math.max(1, (outbox.pending + outbox.processing + outbox.published)) * 100) : 0}%` }} /></div><strong>{number(outbox?.pending)}</strong></div>
          <div className="bar-row"><span>Processing</span><div className="bar processing"><i style={{ width: `${outbox?.processing ? Math.max(3, outbox.processing / Math.max(1, (outbox.pending + outbox.processing + outbox.published)) * 100) : 0}%` }} /></div><strong>{number(outbox?.processing)}</strong></div>
          <p className="note">Delivery is at-least-once. Consumers must deduplicate using the stable event ID.</p>
        </article>
        <article className="panel">
          <div className="panel-heading"><div><p className="eyebrow">SYNC ACTIVITY</p><h2>Connector checkpoints</h2></div></div>
          {overview?.checkpoints.length ? <div className="checkpoint-list">{overview.checkpoints.map((item) => <div className="checkpoint" key={item.connector}><strong>{item.connector}</strong><span>{timestamp(item.updated_at)}</span></div>)}</div> : <p className="empty">No sync checkpoints recorded for this tenant.</p>}
        </article>
      </section>

      <section className="panel errors-panel">
        <div className="panel-heading"><div><p className="eyebrow">NEEDS ATTENTION</p><h2>Recent delivery errors</h2></div><span className="count">Last 10 recorded errors</span></div>
        {overview?.recent_errors.length ? <div className="table-wrap"><table><thead><tr><th>Event</th><th>Topic</th><th>Attempts</th><th>Last error</th><th>Created</th></tr></thead><tbody>{overview.recent_errors.map((item) => <tr key={item.event_id}><td className="mono">{item.event_id.slice(0, 12)}</td><td>{item.topic}</td><td>{item.attempts}</td><td>{item.message}</td><td>{timestamp(item.created_at)}</td></tr>)}</tbody></table></div> : <p className="empty">No recorded outbox errors.</p>}
      </section>
      <footer>Enterprise Intelligence Platform <span>Read-only monitoring · Operational actions are not enabled in this console</span></footer>
    </main>
  );
}