import React, { useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import axios from "axios";
import { CheckCircle2, Mail } from "lucide-react";
import AuthCard from "../components/AuthCard";
import AuthInput from "../components/AuthInput";
import AuthButton from "../components/AuthButton";
import { AuthLayout } from "../components/auth/AuthLayout";

const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [error, setError] = useState<string | undefined>(undefined);

  const validateEmail = (value: string): boolean => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(value);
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

      await axios.post("/user/forgot-password", {
        email,
      });

      toast.success("If an account exists, password reset instructions will be sent.", {
        id: "forgot-password",
      });
      setIsSubmitted(true);
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const errorMessage =
          err.response?.data?.detail ||
          err.response?.data?.message ||
          "Failed to send reset email. Please try again.";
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
      badgeText="Account Recovery"
      headline="Regain access to your UniGuru workspace safely."
      description="Enter the email address associated with your account and we will send instructions to set a new password."
      footer={
        <div className="space-y-1.5 text-sm text-ink-secondary">
          <p>
            Remember your password?{" "}
            <Link
              to="/login"
              className="font-semibold text-accent hover:underline"
            >
              Sign in here
            </Link>
          </p>
          <p>
            Don&apos;t have an account?{" "}
            <Link
              to="/signup"
              className="font-medium text-ink-muted hover:text-ink hover:underline"
            >
              Create one free
            </Link>
          </p>
        </div>
      }
    >
      {!isSubmitted ? (
        <AuthCard
          title="Forgot password"
          subtitle="We will send a password reset link to your registered email."
        >
          <form onSubmit={handleSubmit} className="space-y-4">
            <AuthInput
              type="email"
              name="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (error) setError(undefined);
              }}
              required
              autoComplete="email"
              label="Email Address"
              error={error}
              disabled={isLoading}
            />

            <AuthButton
              type="submit"
              loading={isLoading}
              disabled={isLoading}
              variant="primary"
              className="mt-2"
            >
              <Mail className="w-4 h-4" />
              <span>{isLoading ? "Sending..." : "Send Reset Link"}</span>
            </AuthButton>
          </form>
        </AuthCard>
      ) : (
        <AuthCard
          title="Check your inbox"
          subtitle="If an account exists for this email, reset instructions will be sent."
        >
          <div className="text-center space-y-5 py-2">
            <div className="flex justify-center">
              <div className="w-14 h-14 rounded-2xl bg-status-success-soft text-status-success flex items-center justify-center">
                <CheckCircle2 className="w-7 h-7" />
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-sm text-ink leading-relaxed">
                If an account is registered for{" "}
                <span className="font-semibold text-ink">{email}</span>.
                {" "}Check your inbox for a password reset link.
              </p>
              <p className="text-xs text-ink-secondary">
                Didn&apos;t receive the email? Check your spam folder or{" "}
                <button
                  type="button"
                  onClick={() => {
                    setIsSubmitted(false);
                    setEmail("");
                    setError(undefined);
                  }}
                  className="font-semibold text-accent hover:underline"
                >
                  try a different email
                </button>
                .
              </p>
            </div>
          </div>
        </AuthCard>
      )}
    </AuthLayout>
  );
};

export default ForgotPasswordPage;
