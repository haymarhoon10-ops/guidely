import { useEffect, useState } from "react";
import {
  deleteDocument,
  fetchDocumentDetail,
  fetchDocuments,
  getLogsExportUrl,
  reindexDocuments,
} from "../api";
import DocumentEditor from "../components/DocumentEditor";
import ErrorBanner from "../components/ErrorBanner";
import UploadForm from "../components/UploadForm";

export default function AdminPage({ auth }) {
  const [documents, setDocuments] = useState([]);
  const [editingDoc, setEditingDoc] = useState(null);
  const [loading, setLoading] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadDocuments() {
    setLoading(true);
    try {
      const data = await fetchDocuments();
      setDocuments(data.documents || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDocuments();
  }, []);

  async function handleReindex(force = false) {
    setError("");
    setNotice("");
    setReindexing(true);
    try {
      const res = await reindexDocuments(force, auth);
      setNotice(
        `Re-index complete in ${res.duration_ms} ms: ${res.files_indexed} indexed, ${res.files_skipped} skipped, ${res.cache_hits} cache hits, ${res.new_embeddings} new embeddings.`
      );
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setReindexing(false);
    }
  }

  async function handleEditClick(docId) {
    setError("");
    try {
      const detail = await fetchDocumentDetail(docId);
      setEditingDoc(detail);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteClick(docId, filename) {
    setError("");
    setNotice("");
    try {
      await deleteDocument(docId, auth);
      if (editingDoc && editingDoc.document.doc_id === docId) {
        setEditingDoc(null);
      }
      setNotice(`Removed "${filename}" from the knowledge index.`);
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    }
  }

  function handleSaved(message) {
    setNotice(message);
    setEditingDoc(null);
    loadDocuments();
  }

  return (
    <section>
      <div className="page-header">
        <h1>Document Admin</h1>
        <p>
          Upload new files, edit existing documents, trigger vector re-indexing, and export query logs.
        </p>
      </div>

      {auth.role !== "admin" && (
        <div className="error-banner">
          <span>
            You are currently viewing as Reader. Click Admin Login in the top bar (default password: admin123) to upload, edit, delete, or re-index documents.
          </span>
        </div>
      )}

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      {notice && <div className="success-banner">{notice}</div>}

      <div className="card">
        <div className="toolbar-row" style={{ marginBottom: 0 }}>
          <div>
            <strong>Index Actions</strong>
            <div style={{ color: "#475569", fontSize: "0.88rem" }}>
              Smart re-index skips unchanged files and reuses cached embeddings.
            </div>
          </div>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => handleReindex(false)}
              disabled={reindexing}
            >
              {reindexing ? "Indexing..." : "Re-index Changed Docs"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => handleReindex(true)}
              disabled={reindexing}
            >
              Force Re-index All
            </button>
            <a
              href={getLogsExportUrl()}
              className="btn btn-secondary"
              style={{ textDecoration: "none" }}
            >
              Export Query Logs (CSV)
            </a>
          </div>
        </div>
      </div>

      <div className="admin-grid">
        <UploadForm
          auth={auth}
          onSuccess={handleSaved}
          onError={(msg) => setError(msg)}
        />
        <DocumentEditor
          editingDoc={editingDoc}
          auth={auth}
          onCancel={() => setEditingDoc(null)}
          onSaved={handleSaved}
          onError={(msg) => setError(msg)}
        />
      </div>

      <div className="card">
        <div className="toolbar-row">
          <h2 style={{ margin: 0, fontSize: "1.15rem" }}>
            Indexed Documents ({documents.length})
          </h2>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={loadDocuments}
            disabled={loading}
          >
            Refresh List
          </button>
        </div>

        {documents.length === 0 ? (
          <div className="empty-state">
            No documents indexed yet. Click Re-index Changed Docs to index sample documents.
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Category</th>
                  <th>Tags</th>
                  <th>Chunks</th>
                  <th>Source</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr key={doc.doc_id}>
                    <td>
                      <strong>{doc.filename}</strong>
                    </td>
                    <td>
                      <span className="badge badge-blue">{doc.category}</span>
                    </td>
                    <td>{(doc.tags || []).join(", ")}</td>
                    <td>{doc.chunk_count}</td>
                    <td>{doc.source_type}</td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleEditClick(doc.doc_id)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDeleteClick(doc.doc_id, doc.filename)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
