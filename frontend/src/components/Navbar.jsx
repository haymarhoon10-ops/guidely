import { useState } from "react";
import { loginRole } from "../api";

export default function Navbar({ activePage, onNavigate, auth, onAuthChange }) {
  const [showModal, setShowModal] = useState(false);
  const [password, setPassword] = useState("");
  const [loginError, setLoginError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleAdminLogin(e) {
    e.preventDefault();
    setLoginError("");
    setLoading(true);
    try {
      const data = await loginRole("admin", password);
      onAuthChange({ role: data.role, token: data.token });
      setPassword("");
      setShowModal(false);
    } catch (err) {
      setLoginError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function switchToReader() {
    onAuthChange({ role: "reader", token: "" });
  }

  return (
    <>
      <header className="navbar">
        <div className="navbar-inner">
          <div className="brand">
            <span className="brand-icon">G</span>
            <span>Guidely</span>
          </div>

          <nav className="nav-links">
            <button
              type="button"
              className={`nav-btn ${activePage === "search" ? "active" : ""}`}
              onClick={() => onNavigate("search")}
            >
              Ask Assistant
            </button>
            <button
              type="button"
              className={`nav-btn ${activePage === "admin" ? "active" : ""}`}
              onClick={() => onNavigate("admin")}
            >
              Admin Docs
            </button>
            <button
              type="button"
              className={`nav-btn ${activePage === "metrics" ? "active" : ""}`}
              onClick={() => onNavigate("metrics")}
            >
              Metrics
            </button>
          </nav>

          <div className="role-box">
            <span className={`role-pill ${auth.role === "admin" ? "admin" : ""}`}>
              {auth.role}
            </span>
            {auth.role === "admin" ? (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={switchToReader}
              >
                Switch to Reader
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => setShowModal(true)}
              >
                Admin Login
              </button>
            )}
          </div>
        </div>
      </header>

      {showModal && (
        <div className="modal-backdrop" onClick={() => setShowModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Admin Sign In</h3>
            <p style={{ color: "#475569", fontSize: "0.9rem" }}>
              Enter the admin password from your .env file to upload, edit, or re-index documents.
            </p>
            {loginError && <div className="error-banner">{loginError}</div>}
            <form onSubmit={handleAdminLogin}>
              <div className="form-group">
                <label htmlFor="admin-password">Admin Password</label>
                <input
                  id="admin-password"
                  type="password"
                  className="input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter admin password"
                  required
                />
              </div>
              <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? "Signing in..." : "Sign In"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
