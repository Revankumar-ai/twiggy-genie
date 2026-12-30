
import { useState } from "react";
import "./PasswordRecovery.css";
import {
  requestPasswordOTP,
  verifyPasswordOTP,
  resetPassword,
  type PasswordResetRole,
} from "./api";

interface PasswordRecoveryProps {
  accountType: PasswordResetRole;
  onBack: () => void;
}

export default function PasswordRecovery({
  accountType,
  onBack,
}: PasswordRecoveryProps) {
  const [step, setStep] = useState<1 | 2 | 3>(1);

  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [resetToken, setResetToken] = useState("");

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const accountLabel =
    accountType === "customer"
      ? "Customer"
      : accountType === "restaurant"
      ? "Restaurant"
      : accountType === "delivery"
      ? "Delivery Partner"
      : "Admin";

  async function handleSendOTP(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await requestPasswordOTP(accountType, email);
      setMessage(result.message);
      setStep(2);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to send OTP."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyOTP(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await verifyPasswordOTP(accountType, email, otp);
      setResetToken(result.reset_token);
      setMessage("OTP verified successfully.");
      setStep(3);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Invalid or expired OTP."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleResetPassword(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setMessage("");

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (newPassword.length < 8 || newPassword.length > 72) {
      setError("Password must contain 8 to 72 characters.");
      return;
    }

    setLoading(true);

    try {
      const result = await resetPassword(
        accountType,
        email,
        resetToken,
        newPassword
      );

      setMessage(result.message);
      setStep(1);
      setOtp("");
      setResetToken("");
      setNewPassword("");
      setConfirmPassword("");
      setEmail("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to reset password."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="password-recovery-container">
      <div className="password-recovery-card">
        <button
          type="button"
          className="password-recovery-back"
          onClick={onBack}
        >
          ← Back to Login
        </button>

        <div className="password-recovery-header">
          <h2>Reset Password</h2>
          <p>{accountLabel} Account</p>
        </div>

        <div className="password-recovery-steps">
          <span className={step >= 1 ? "active" : ""}>1. Email</span>
          <span className={step >= 2 ? "active" : ""}>2. OTP</span>
          <span className={step >= 3 ? "active" : ""}>3. Password</span>
        </div>

        {error && (
          <div className="password-recovery-error" role="alert">
            {error}
          </div>
        )}

        {message && (
          <div className="password-recovery-message" role="status">
            {message}
          </div>
        )}

        {step === 1 && (
          <form onSubmit={handleSendOTP}>
            <label htmlFor="recovery-email">Registered Email</label>
            <input
              id="recovery-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your registered email"
              autoComplete="email"
              required
            />

            <button type="submit" disabled={loading}>
              {loading ? "Sending..." : "Send OTP"}
            </button>
          </form>
        )}

        {step === 2 && (
          <form onSubmit={handleVerifyOTP}>
            <p>
              Enter the six-digit OTP sent to <strong>{email}</strong>.
            </p>

            <label htmlFor="recovery-otp">Verification OTP</label>
            <input
              id="recovery-otp"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="[0-9]{6}"
              value={otp}
              onChange={(e) =>
                setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))
              }
              placeholder="Enter 6-digit OTP"
              required
            />

            <button type="submit" disabled={loading || otp.length !== 6}>
              {loading ? "Verifying..." : "Verify OTP"}
            </button>
          </form>
        )}

        {step === 3 && (
          <form onSubmit={handleResetPassword}>
            <label htmlFor="new-password">New Password</label>
            <input
              id="new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Enter new password"
              autoComplete="new-password"
              minLength={8}
              maxLength={72}
              required
            />

            <label htmlFor="confirm-new-password">
              Confirm New Password
            </label>
            <input
              id="confirm-new-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm new password"
              autoComplete="new-password"
              minLength={8}
              maxLength={72}
              required
            />

            <button type="submit" disabled={loading}>
              {loading ? "Resetting..." : "Reset Password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
