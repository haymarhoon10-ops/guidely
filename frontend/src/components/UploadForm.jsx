import { useState } from "react";
import { uploadDocumentFile } from "../api";

const CATEGORIES = ["Policy", "FAQ", "Guide", "Runbook", "Benefits", "Deployment", "General"];

export default function UploadForm({ auth, onSuccess, onError }) {
  const [file, setFile] = useState(null);
  const [category, setCategory] = useState("General");
  const [tags, setTags] = useState("");
  const [uploading, setUploading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    onError("");
    if (!file) {
      onError("Please choose a file (.txt, .md, .pdf, .json, or .csv) first.");
      return;
    }

    setUploading(true);
    try {
      const result = await uploadDocumentFile(file, category, tags, auth);
      setFile(null);
      setTags("");
      e.target.reset();
      onSuccess(
        `Uploaded and indexed "${result.document.filename}" (${result.chunks_created} chunks, ${result.cache_hits} cache hits, ${result.new_embeddings} new embeddings).`
      );
    } catch (err) {
      onError(err.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="card">
      <h2 style={{ marginTop: 0, fontSize: "1.15rem" }}>Upload Document</h2>
      <p style={{ color: "#475569", fontSize: "0.9rem", marginTop: 0 }}>
        Supported formats: .txt, .md, .pdf, .json, .csv
      </p>

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="doc-file">Select File</label>
          <input
            id="doc-file"
            type="file"
            className="input"
            accept=".txt,.md,.pdf,.json,.csv"
            onChange={(e) => setFile(e.target.files[0] || null)}
          />
        </div>

        <div className="form-group">
          <label htmlFor="upload-category">Category</label>
          <select
            id="upload-category"
            className="select"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label htmlFor="upload-tags">Tags (comma separated)</label>
          <input
            id="upload-tags"
            type="text"
            className="input"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="e.g. hr, security, support"
          />
        </div>

        <button type="submit" className="btn btn-primary" disabled={uploading}>
          {uploading ? "Uploading & Indexing..." : "Upload & Index"}
        </button>
      </form>
    </div>
  );
}
