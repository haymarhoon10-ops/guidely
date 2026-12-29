import { useEffect, useState } from "react";
import { askQuestion, fetchDocuments } from "../api";
import AnswerCard from "../components/AnswerCard";
import ErrorBanner from "../components/ErrorBanner";

const SAMPLE_QUESTIONS = [
  "How many days of PTO do full-time employees get?",
  "What is the Enterprise Severity 1 SLA response time?",
  "How do I declare a SEV-1 incident in Slack?",
  "What is the annual learning and development stipend?",
  "When are standard production releases allowed?",
];

export default function SearchPage() {
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState("All");
  const [topK, setTopK] = useState(3);
  const [categories, setCategories] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchDocuments()
      .then((data) => setCategories(data.categories || []))
      .catch(() => {});
  }, []);

  async function submitQuestion(textToAsk) {
    setError("");
    const trimmed = textToAsk.trim();
    if (!trimmed) {
      setError("Please enter a question before searching.");
      return;
    }

    setLoading(true);
    try {
      const priorTurns = history.map((item) => ({
        question: item.question,
        answer: item.answer,
      }));
      const result = await askQuestion(trimmed, {
        topK: Number(topK),
        category,
        history: priorTurns,
      });
      setHistory((prev) => [result, ...prev]);
      setQuestion("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    submitQuestion(question);
  }

  return (
    <section>
      <div className="page-header">
        <h1>Ask Guidely</h1>
        <p>
          Search internal policies, runbooks, FAQs, and engineering guides with grounded answers and exact source snippets.
        </p>
      </div>

      <div className="card">
        <form className="search-form" onSubmit={handleFormSubmit}>
          <div className="search-row">
            <input
              type="text"
              className="input search-input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question about company policies, SLAs, onboarding, or deployments..."
            />

            <select
              className="select filter-select"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              aria-label="Filter by category"
            >
              <option value="All">All Categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            <select
              className="select"
              style={{ width: "110px" }}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              aria-label="Top K results"
            >
              <option value={3}>Top 3</option>
              <option value={5}>Top 5</option>
              <option value={8}>Top 8</option>
            </select>

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? "Searching..." : "Ask"}
            </button>
          </div>

          <div className="chip-row">
            <span className="chip-label">Try asking:</span>
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                className="chip"
                onClick={() => submitQuestion(q)}
                disabled={loading}
              >
                {q}
              </button>
            ))}
          </div>
        </form>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {history.length > 0 && (
        <div className="toolbar-row">
          <span style={{ color: "#475569", fontSize: "0.9rem", fontWeight: 600 }}>
            Conversation History ({history.length}) — follow-up questions automatically use prior context
          </span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setHistory([])}
          >
            Clear History
          </button>
        </div>
      )}

      {history.length === 0 ? (
        <div className="card empty-state">
          <p style={{ margin: 0 }}>
            Ask a question above or click a sample query to see a concise answer with ranked source snippets.
          </p>
        </div>
      ) : (
        history.map((item, idx) => <AnswerCard key={`${item.question}-${idx}`} item={item} />)
      )}
    </section>
  );
}
