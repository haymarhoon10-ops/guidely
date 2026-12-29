function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function renderHighlightedSnippet(text, terms) {
  if (!terms || terms.length === 0) {
    return text;
  }

  const pattern = new RegExp(`(${terms.map(escapeRegex).join("|")})`, "gi");
  const parts = text.split(pattern);

  return parts.map((part, idx) => {
    const isMatch = terms.some((t) => t.toLowerCase() === part.toLowerCase());
    if (isMatch) {
      return <mark key={idx}>{part}</mark>;
    }
    return <span key={idx}>{part}</span>;
  });
}

export default function SourceCard({ source, rank }) {
  const scorePercent = Math.round(source.score * 100);

  return (
    <div className="source-card">
      <div className="source-top">
        <span className="source-name">
          #{rank} {source.filename}
        </span>
        <div className="meta-badges">
          <span className="badge badge-blue">{source.category}</span>
          <span className="badge">Chunk {source.chunk_index + 1}</span>
          <span className="badge badge-green">{scorePercent}% match</span>
        </div>
      </div>
      <p className="source-snippet">
        {renderHighlightedSnippet(source.snippet, source.highlighted_terms)}
      </p>
    </div>
  );
}
