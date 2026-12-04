import React, { useState } from "react";
import { Link } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import toast from "react-hot-toast";
import axios from "axios";
import AuthCard from "../components/AuthCard";
import AuthInput from "../components/AuthInput";
import AuthButton from "../components/AuthButton";
import { faCircleCheck, faEnvelope } from "@fortawesome/free-solid-svg-icons";

const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [error, setError] = useState<string | undefined>(undefined);

  const validateEmail = (email: string): boolean => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    if (!email.trim()) {
      setError("Email address is required");
      return;
    }

    if (!validateEmail(email)) {
      setError("Please enter a valid email address");
      return;
    }

    setIsLoading(true);
    setError(undefined);

    try {
      toast.loading("Sending reset email...", { id: "forgot-password" });

      await axios.post("/api/v1/user/forgot-password", {
        email,
      });

      toast.success("Password reset email sent! Check your inbox.", {
        id: "forgot-password"
      });
      setIsSubmitted(true);
    } catch (error: any) {
      console.error("Forgot password failed:", error);
      if (axios.isAxiosError(error)) {
        const errorMessage = error.response?.data?.message || "Failed to send reset email. Please try again.";
        setError(errorMessage);
        toast.error(errorMessage, { id: "forgot-password" });
      } else {
        const errorMsg = "An unexpected error occurred. Please try again.";
        setError(errorMsg);
        toast.error(errorMsg, { id: "forgot-password" });
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AuthLayout
      links={
        <>
          <p>Remember your password? <Link className="auth-link" to="/login">Back to Login</Link></p>
          <div className="auth-link-row">
            <Link className="auth-link auth-link--muted" to="/signup">Create an account</Link>
            <Link className="auth-link auth-link--muted" to="/">Back to Home</Link>
          </div>
        </>
      }
    >
      {!isSubmitted ? (
        <AuthCard
          title="Forgot Password"
          subtitle="Enter the email you use for UniGuru to request a password reset link."
          icon={faEnvelope}
        >
          <form onSubmit={handleSubmit}>
            <AuthInput
              type="email"
              name="email"
              placeholder="Enter your email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (error) setError(undefined);
              }}
              required
              autoComplete="email"
              label="Email"
              error={error}
            />

            <AuthButton
              type="submit"
              loading={isLoading}
              disabled={isLoading}
              variant="primary"
            >
              {isLoading ? "Sending..." : "Send Reset Email"}
            </AuthButton>
          </form>
        </AuthCard>
      ) : (
        <AuthCard title="Email Sent!" subtitle="Check your inbox for the next step." icon={faCircleCheck} tone="success">
          <p className="auth-feedback auth-feedback--success" role="status">
            We sent a password reset link to <strong>{email}</strong>.
          </p>
          <p className="auth-recovery-help">
            Didn’t receive the email? Check your spam folder or{" "}
            <button
              type="button"
              className="auth-link"
              onClick={() => {
                setIsSubmitted(false);
                setEmail("");
                setError(undefined);
              }}
            >
              try again
            </button>
            .
          </p>
        </AuthCard>
      )}
    </AuthLayout>
  );
};

export default ForgotPasswordPage;
