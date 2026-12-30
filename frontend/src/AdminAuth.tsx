
import { useState } from "react";
import { loginAdmin } from "./api";
import PasswordRecovery from "./PasswordRecovery";

interface AdminAuthProps {
  onLogin: () => void;
  onBack: () => void;
}

function AdminAuth({ onLogin, onBack }: AdminAuthProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showRecovery, setShowRecovery] = useState(false);

  async function handleLogin(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      await loginAdmin(email.trim(), password);
      onLogin();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Admin login failed."
      );
    } finally {
      setLoading(false);
    }
  }

  if (showRecovery) {
    return (
      <PasswordRecovery
        accountType="admin"
        onBack={() => setShowRecovery(false)}
      />
    );
  }

  return (
    <div className="app auth-background">
      <header className="navbar">
        <h2>🍃 Twiggy Genie</h2>
        <span>Administrator Portal</span>
      </header>

      <main className="container">
        <section className="auth-card">
          <div className="auth-heading">
            <div className="auth-logo">🛡️</div>
            <h1>Admin Login</h1>
            <p>Sign in to manage the Twiggy Genie platform.</p>
          </div>

          <form onSubmit={handleLogin}>
            <div className="auth-field">
              <label htmlFor="admin-email">Admin Email</label>
              <input
                id="admin-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Enter admin email"
                autoComplete="username"
                required
              />
            </div>

            <div className="auth-field">
              <label htmlFor="admin-password">Password</label>

              <div className="password-input-wrapper">
                <input
                  id="admin-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter admin password"
                  autoComplete="current-password"
                  maxLength={72}
                  required
                />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>

              <div style={{ textAlign: "right", marginTop: "8px" }}>
                <button
                  type="button"
                  onClick={() => setShowRecovery(true)}
                  style={{
                    background: "transparent",
                    border: "none",
                    color: "#16a34a",
                    padding: "0",
                    fontSize: "14px",
                    fontWeight: 600,
                    cursor: "pointer",
                    whiteSpace: "nowrap",
                  }}
                >
                  Forgot Password?
                </button>
              </div>
            </div>

            {error && (
              <p className="error" role="alert">{error}</p>
            )}

            <button
              type="submit"
              className="auth-submit"
              disabled={loading}
            >
              {loading ? "Signing in..." : "Admin Login →"}
            </button>
          </form>

          <p className="auth-switch">
            <button type="button" onClick={onBack}>
              ← Back to Role Selection
            </button>
          </p>
        </section>
      </main>
    </div>
  );
}

export default AdminAuth;
