import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle } from "lucide-react";
import toast from "react-hot-toast";
import AuthCard from "./AuthCard";
import AuthInput from "./AuthInput";
import AuthButton from "./AuthButton";
import GoogleOAuthProduction from "./GoogleOAuthProduction";
import { useAuth } from "../context/AuthContext";

interface LoginboxProps {
  onLoginSuccess: () => void;
}

function formatLoginErrorMessage(rawMessage: string): {
  message: string;
  showGoogleHint: boolean;
} {
  const lower = rawMessage.toLowerCase();
  const isInvalidCreds =
    lower.includes("invalid email or password") ||
    lower.includes("invalid username or password") ||
    lower.includes("incorrect password");

  if (isInvalidCreds) {
    return {
      message:
        "Invalid email or password. If you originally signed up with Google, please use \"Continue with Google\" below or \"Forgot password?\" to set a password.",
      showGoogleHint: true,
    };
  }

  if (lower.includes("network error") || lower.includes("failed to fetch")) {
    return {
      message:
        "Unable to reach the authentication server. Check your connection and try again.",
      showGoogleHint: false,
    };
  }

  return {
    message: rawMessage || "Sign in failed. Please check your credentials and try again.",
    showGoogleHint: false,
  };
}

const Loginbox: React.FC<LoginboxProps> = ({ onLoginSuccess }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorInfo, setErrorInfo] = useState<{
    message: string;
    showGoogleHint: boolean;
  } | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const { login, googleLogin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const rawFrom = (location.state as { from?: unknown } | null)?.from;
  const redirectTarget =
    typeof rawFrom === "string" &&
    rawFrom.startsWith("/") &&
    !rawFrom.startsWith("//") &&
    !rawFrom.startsWith("/login") &&
    !rawFrom.startsWith("/signup")
      ? rawFrom
      : "/chatpage";

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorInfo(null);
    toast.loading("Signing you in...", { id: "login" });

    try {
      await login(email, password);

      toast.success("Welcome back! Redirecting...", { id: "login" });
      onLoginSuccess();
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      console.error("Login failed:", err);
      const raw =
        err instanceof Error
          ? err.message
          : "Invalid email or password. Please try again.";
      const formatted = formatLoginErrorMessage(raw);
      setErrorInfo(formatted);
      toast.error(
        formatted.showGoogleHint
          ? "Invalid credentials — or sign in with Google below."
          : formatted.message,
        { id: "login" }
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleSuccess = async (credential: string) => {
    setIsLoading(true);
    setErrorInfo(null);
    toast.loading("Signing in with Google...", { id: "google-login" });

    try {
      await googleLogin(credential);

      toast.success("Welcome! Redirecting...", { id: "google-login" });
      onLoginSuccess();
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      console.error("Google login failed:", err);
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Google authentication failed. Please try again.";
      setErrorInfo({ message: errorMessage, showGoogleHint: false });
      toast.error(errorMessage, { id: "google-login" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleError = (err: unknown) => {
    console.error("Google OAuth error:", err);
    toast.error("Google authentication failed. Please try again.", {
      id: "google-login",
    });
  };

  return (
    <AuthCard
      title="Welcome back"
      subtitle="Sign in to continue studying with your personal AI Gurus."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {errorInfo && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger-soft px-3.5 py-3 text-xs sm:text-sm text-status-danger"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-1 leading-relaxed">
              <p className="font-medium">{errorInfo.message}</p>
            </div>
          </div>
        )}

        <AuthInput
          type="email"
          name="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (errorInfo) setErrorInfo(null);
          }}
          required
          autoComplete="email"
          label="Email"
          disabled={isLoading}
        />

        <AuthInput
          type="password"
          name="password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            if (errorInfo) setErrorInfo(null);
          }}
          required
          autoComplete="current-password"
          label="Password"
          disabled={isLoading}
          labelAction={
            <Link
              to="/forgot-password"
              className="text-xs font-medium text-accent hover:underline"
            >
              Forgot password?
            </Link>
          }
        />

        <AuthButton
          type="submit"
          loading={isLoading}
          disabled={isLoading}
          variant="primary"
          className="mt-2"
        >
          {isLoading ? "Logging in..." : "Log In"}
        </AuthButton>

        {/* Divider */}
        <div className="relative flex items-center py-2">
          <div className="flex-1 border-t border-line-subtle" />
          <span className="px-3 text-xs font-medium uppercase tracking-wider text-ink-muted">
            or continue with
          </span>
          <div className="flex-1 border-t border-line-subtle" />
        </div>

        {/* Google OAuth Button */}
        <div
          className={`relative rounded-xl transition-all ${
            errorInfo?.showGoogleHint ? "ring-2 ring-accent/60 p-0.5" : ""
          }`}
        >
          <GoogleOAuthProduction
            onSuccess={handleGoogleSuccess}
            onError={handleGoogleError}
            disabled={isLoading}
            text="Continue with Google"
            className="w-full"
          />
        </div>
      </form>
    </AuthCard>
  );
};

export default Loginbox;
