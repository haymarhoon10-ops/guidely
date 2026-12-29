import SourceCard from "./SourceCard";

export default function AnswerCard({ item }) {
  return (
    <article className="card">
      <div className="answer-header">
        <h2 className="answer-question">{item.question}</h2>
        <div className="meta-badges">
          <span className="badge badge-blue">{item.latency_ms} ms</span>
          <span className={`badge ${item.cache_hit ? "badge-green" : "badge-amber"}`}>
            {item.cache_hit ? "Embedding Cache Hit" : "Fresh Embedding"}
          </span>
          <span className="badge">{item.provider}</span>
        </div>
      </div>

      <p className="answer-text">{item.answer}</p>

      <h3 className="sources-heading">
        Referenced Sources ({item.sources.length})
      </h3>
      <div className="sources-grid">
        {item.sources.map((src, index) => (
          <SourceCard key={src.chunk_id} source={src} rank={index + 1} />
        ))}
      </div>
    </article>
  );
}
