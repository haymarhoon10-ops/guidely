import { useEffect, useState } from "react";
import { createDocument, updateDocument } from "../api";

const CATEGORIES = ["Policy", "FAQ", "Guide", "Runbook", "Benefits", "Deployment", "General"];

export default function DocumentEditor({ editingDoc, auth, onCancel, onSaved, onError }) {
  const [filename, setFilename] = useState("");
  const [category, setCategory] = useState("General");
  const [tags, setTags] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);

  const isEditing = Boolean(editingDoc);

  useEffect(() => {
    if (editingDoc) {
      setFilename(editingDoc.document.filename);
      setCategory(editingDoc.document.category || "General");
      setTags((editingDoc.document.tags || []).join(", "));
      setContent(editingDoc.content || "");
    } else {
      setFilename("");
      setCategory("General");
      setTags("");
      setContent("");
    }
  }, [editingDoc]);

  async function handleSubmit(e) {
    e.preventDefault();
    onError("");

    const tagList = tags
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    setSaving(true);
    try {
      if (isEditing) {
        const res = await updateDocument(
          editingDoc.document.doc_id,
          { content, category, tags: tagList },
          auth
        );
        onSaved(
          `Updated "${res.document.filename}" (${res.chunks_created} chunks, ${res.cache_hits} cache hits, ${res.new_embeddings} new embeddings).`
        );
      } else {
        const res = await createDocument(
          { filename, content, category, tags: tagList },
          auth
        );
        setFilename("");
        setTags("");
        setContent("");
        onSaved(
          `Created and indexed "${res.document.filename}" (${res.chunks_created} chunks).`
        );
      }
    } catch (err) {
      onError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="card">
      <div className="toolbar-row">
        <h2 style={{ margin: 0, fontSize: "1.15rem" }}>
          {isEditing ? `Edit: ${filename}` : "Create New Document"}
        </h2>
        {isEditing && (
          <button type="button" className="btn btn-secondary btn-sm" onClick={onCancel}>
            Cancel Edit
          </button>
        )}
      </div>

      <form onSubmit={handleSubmit}>
        {!isEditing && (
          <div className="form-group">
            <label htmlFor="editor-filename">Filename</label>
            <input
              id="editor-filename"
              type="text"
              className="input"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
              placeholder="e.g. release-checklist.txt"
              required
            />
          </div>
        )}

        <div className="form-group">
          <label htmlFor="editor-category">Category</label>
          <select
            id="editor-category"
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
          <label htmlFor="editor-tags">Tags (comma separated)</label>
          <input
            id="editor-tags"
            type="text"
            className="input"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="e.g. onboarding, api, policy"
          />
        </div>

        <div className="form-group">
          <label htmlFor="editor-content">Document Content</label>
          <textarea
            id="editor-content"
            className="textarea"
            rows={8}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Write or paste the document text here..."
            required
          />
        </div>

        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving & Indexing..." : isEditing ? "Save & Re-index" : "Create & Index"}
        </button>
      </form>
    </div>
  );
}
