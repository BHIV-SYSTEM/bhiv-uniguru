import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { faRightToBracket } from "@fortawesome/free-solid-svg-icons";
import toast from "react-hot-toast";
import AuthCard from "./AuthCard";
import AuthInput from "./AuthInput";
import AuthButton from "./AuthButton";
import GoogleOAuthProduction from "./GoogleOAuthProduction";
import { useAuth } from "../context/AuthContext";

interface LoginboxProps {
  onLoginSuccess: () => void;
}

const Loginbox: React.FC<LoginboxProps> = ({ onLoginSuccess }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | undefined>(undefined);
  const [isLoading, setIsLoading] = useState(false);
  const { login, googleLogin } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsLoading(true);
    setError(undefined);
    toast.loading("Signing you in...", { id: "login" });

    try {
      await login(email, password);

      toast.success("Welcome back! Redirecting to chat...", { id: "login" });
      onLoginSuccess();
      navigate("/chatpage");
    } catch (err) {
      console.error("Login failed:", err);
      const errorMessage = err instanceof Error ? err.message : "Invalid username or password. Please try again.";
      setError(errorMessage);
      toast.error(errorMessage, { id: "login" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleSuccess = async (credential: string) => {
    setIsLoading(true);
    setError(undefined);
    toast.loading("Signing in with Google...", { id: "google-login" });

    try {
      await googleLogin(credential);

      toast.success("Welcome! Redirecting to chat...", { id: "google-login" });
      onLoginSuccess();
      navigate("/chatpage");
    } catch (err) {
      console.error("Google login failed:", err);
      const errorMessage = err instanceof Error ? err.message : "Google authentication failed. Please try again.";
      setError(errorMessage);
      toast.error(errorMessage, { id: "google-login" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleError = (error: any) => {
    console.error("Google OAuth error:", error);
    toast.error("Google authentication failed. Please try again.", { id: "google-login" });
  };

  return (
    <AuthCard title="Welcome Back" subtitle="Log in to return to your learning space." icon={faRightToBracket}>
      <form onSubmit={handleSubmit}>
        <AuthInput
          type="email"
          name="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          autoComplete="email"
          label="Email"
          error={error}
        />

        <AuthInput
          type="password"
          name="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          autoComplete="current-password"
          label="Password"
        />

        <div className="auth-field-link">
          <Link to="/forgot-password" className="auth-link">Forgot your password?</Link>
        </div>

        <AuthButton
          type="submit"
          loading={isLoading}
          disabled={isLoading}
          variant="primary"
        >
          {isLoading ? "Logging in..." : "Log In"}
        </AuthButton>

        <div className="auth-alternative">
          <div className="auth-divider"><span>or</span></div>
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