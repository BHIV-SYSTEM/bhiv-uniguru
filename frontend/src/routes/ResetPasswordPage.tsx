import React, { useState } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "react-hot-toast";
import AuthLayout from "../components/AuthLayout";
import AuthCard from "../components/AuthCard";
import AuthInput from "../components/AuthInput";
import AuthButton from "../components/AuthButton";
import { faKey, faTriangleExclamation } from "@fortawesome/free-solid-svg-icons";

interface FieldErrors {
  password?: string;
  confirmPassword?: string;
  general?: string;
}

const ResetPasswordPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errors, setErrors] = useState<FieldErrors>({});

  const token = searchParams.get("token");

  const validateForm = (): boolean => {
    const newErrors: FieldErrors = {};

    if (!password) {
      newErrors.password = "Password is required";
    } else if (password.length < 6) {
      newErrors.password = "Password must be at least 6 characters";
    }

    if (!confirmPassword) {
      newErrors.confirmPassword = "Please confirm your password";
    } else if (password !== confirmPassword) {
      newErrors.confirmPassword = "Passwords do not match";
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    if (!validateForm()) {
      return;
    }

    setIsLoading(true);
    setErrors({});

    try {
      toast.loading("Resetting password...", { id: "reset-password" });
      
      // Replace with your actual API endpoint
      await axios.post("/api/v1/user/reset-password", {
        token,
        password,
      });

      toast.success("Password reset successfully! Redirecting to login...", {
        id: "reset-password"
      });

      // Redirect to login page after successful reset
      setTimeout(() => {
        navigate("/login");
      }, 2000);
    } catch (error) {
      console.error("Reset password failed:", error);
      if (axios.isAxiosError(error)) {
        const errorMessage = error.response?.data?.message || "Failed to reset password. Please try again.";
        setErrors({ general: errorMessage });
        toast.error(errorMessage, { id: "reset-password" });
      } else {
        const errorMsg = "An unexpected error occurred. Please try again.";
        setErrors({ general: errorMsg });
        toast.error(errorMsg, { id: "reset-password" });
      }
    } finally {
      setIsLoading(false);
    }
  };

  if (!token) {
    return (
      <AuthLayout showPartner={false}>
        <AuthCard
          title="Invalid Reset Link"
          subtitle="This link is missing reset information. Request a new link to continue."
          icon={faTriangleExclamation}
          tone="warning"
        >
          <AuthButton onClick={() => navigate("/forgot-password")} variant="primary">
            Request New Reset Link
          </AuthButton>
        </AuthCard>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      showPartner={false}
      links={
        <>
          <p>Remember your password? <Link className="auth-link" to="/login">Back to Login</Link></p>
          <Link className="auth-link auth-link--muted" to="/">Back to Home</Link>
        </>
      }
    >
      <AuthCard
        title="Reset Password"
        subtitle="Enter your new password twice to confirm it."
        icon={faKey}
      >
        <form onSubmit={handleSubmit}>
          <AuthInput
            type="password"
            name="password"
            placeholder="New Password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (errors.password) {
                setErrors(prev => ({ ...prev, password: undefined }));
              }
            }}
            required
            autoComplete="new-password"
            label="New Password"
            error={errors.password}
            disabled={isLoading}
          />

          <AuthInput
            type="password"
            name="confirmPassword"
            placeholder="Confirm New Password"
            value={confirmPassword}
            onChange={(e) => {
              setConfirmPassword(e.target.value);
              if (errors.confirmPassword) {
                setErrors(prev => ({ ...prev, confirmPassword: undefined }));
              }
            }}
            required
            autoComplete="new-password"
            label="Confirm Password"
            error={errors.confirmPassword}
            disabled={isLoading}
          />

          {/* General error message */}
          {errors.general && (
            <p className="auth-feedback auth-feedback--error" role="alert">
              {errors.general}
            </p>
          )}

          <AuthButton
            type="submit"
            loading={isLoading}
            disabled={isLoading}
            variant="primary"
          >
            {isLoading ? "Resetting..." : "Reset Password"}
          </AuthButton>
        </form>
      </AuthCard>
    </AuthLayout>
  );
};

export default ResetPasswordPage;
