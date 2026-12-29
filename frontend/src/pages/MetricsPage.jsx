import { useEffect, useState } from "react";
import { fetchHealth, fetchMetrics, getLogsExportUrl } from "../api";
import ErrorBanner from "../components/ErrorBanner";

export default function MetricsPage() {
  const [health, setHealth] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadStats() {
    setLoading(true);
    setError("");
    try {
      const [h, m] = await Promise.all([fetchHealth(), fetchMetrics()]);
      setHealth(h);
      setMetrics(m);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadStats();
  }, []);

  return (
    <section>
      <div className="toolbar-row">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <h1>System Health & Metrics</h1>
          <p>Live auto-logged latency, embedding cache hit rate, indexing throughput, and error counts.</p>
        </div>
        <div style={{ display: "flex", gap: "8px" }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={loadStats}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
          <a
            href={getLogsExportUrl()}
            className="btn btn-primary"
            style={{ textDecoration: "none" }}
          >
            Download CSV Logs
          </a>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {health && metrics && (
        <>
          <div className="stats-grid">
            <div className="stat-card">
              <div className="stat-label">Service Status</div>
              <div className="stat-value" style={{ color: "#15803d" }}>
                {health.status.toUpperCase()}
              </div>
              <div style={{ fontSize: "0.85rem", color: "#475569" }}>
                Provider: {health.provider}
              </div>
            </div>

            <div className="stat-card">
              <div className="stat-label">Indexed Docs / Chunks</div>
              <div className="stat-value">
                {metrics.documents_count} / {metrics.chunks_count}
              </div>
              <div style={{ fontSize: "0.85rem", color: "#475569" }}>
                Vector dim: {health.vector_dimension}
              </div>
            </div>

            <div className="stat-card">
              <div className="stat-label">Queries Served</div>
              <div className="stat-value">{metrics.queries_served}</div>
              <div style={{ fontSize: "0.85rem", color: "#475569" }}>
                Median: {metrics.latency.median_ms} ms | p95: {metrics.latency.p95_ms} ms
              </div>
            </div>

            <div className="stat-card">
              <div className="stat-label">Embedding Cache Hit Rate</div>
              <div className="stat-value">{metrics.embedding_cache.hit_rate_percent}%</div>
              <div style={{ fontSize: "0.85rem", color: "#475569" }}>
                Hits: {metrics.embedding_cache.cache_hits} | New: {metrics.embedding_cache.new_embeddings_generated}
              </div>
            </div>
          </div>

          <div className="admin-grid">
            <div className="card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>Failure Handling Counts</h2>
              <table className="doc-table">
                <thead>
                  <tr>
                    <th>Error Type</th>
                    <th>Logged Count</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(metrics.error_counts).map(([key, count]) => (
                    <tr key={key}>
                      <td>{key}</td>
                      <td>{count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>Recent Indexing Runs</h2>
              {metrics.recent_indexing_runs.length === 0 ? (
                <div className="empty-state">No indexing runs recorded yet.</div>
              ) : (
                <table className="doc-table">
                  <thead>
                    <tr>
                      <th>Indexed</th>
                      <th>Skipped</th>
                      <th>Cache Hits</th>
                      <th>Time (ms)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.recent_indexing_runs.map((run, idx) => (
                      <tr key={idx}>
                        <td>{run.files_indexed}</td>
                        <td>{run.files_skipped}</td>
                        <td>{run.cache_hits}</td>
                        <td>{run.duration_ms}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
