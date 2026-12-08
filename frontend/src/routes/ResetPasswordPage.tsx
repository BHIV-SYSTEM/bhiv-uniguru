import React, { useState } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "react-hot-toast";
import { AlertTriangle, KeyRound } from "lucide-react";
import AuthCard from "../components/AuthCard";
import AuthInput from "../components/AuthInput";
import AuthButton from "../components/AuthButton";
import { AuthLayout } from "../components/auth/AuthLayout";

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
    } else if (password.length < 10) {
      newErrors.password = "Password must be at least 10 characters";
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

      await axios.post("/user/reset-password", {
        token,
        password,
        confirmPassword,
      });

      toast.success("Password reset successfully! Redirecting to login...", {
        id: "reset-password",
      });

      setTimeout(() => {
        navigate("/login");
      }, 2000);
    } catch (error: unknown) {
      if (axios.isAxiosError(error)) {
        const errorMessage =
          error.response?.data?.detail ||
          error.response?.data?.message ||
          "Failed to reset password. Please try again.";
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

  return (
    <AuthLayout
      badgeText="Security & Access"
      headline="Choose a strong new password for your account."
      description="Once updated, you will be redirected to sign in and resume working with your AI Gurus."
      footer={
        <p className="text-sm text-ink-secondary">
          Remember your password?{" "}
          <Link
            to="/login"
            className="font-semibold text-accent hover:underline"
          >
            Sign in here
          </Link>
        </p>
      }
    >
      {!token ? (
        <AuthCard
          title="Invalid or expired link"
          subtitle="This password reset URL is missing a valid recovery token."
        >
          <div className="text-center space-y-5 py-2">
            <div className="flex justify-center">
              <div className="w-14 h-14 rounded-2xl bg-status-danger-soft text-status-danger flex items-center justify-center">
                <AlertTriangle className="w-7 h-7" />
              </div>
            </div>

            <p className="text-sm text-ink-secondary leading-relaxed">
              This password reset link is invalid or has expired. Request a
              fresh link to continue.
            </p>

            <AuthButton
              onClick={() => navigate("/forgot-password")}
              variant="primary"
            >
              Request New Reset Link
            </AuthButton>
          </div>
        </AuthCard>
      ) : (
        <AuthCard
          title="Reset password"
          subtitle="Enter and confirm your new UniGuru password below."
        >
          <form onSubmit={handleSubmit} className="space-y-4">
            <AuthInput
              type="password"
              name="password"
              placeholder="New password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (errors.password) {
                  setErrors((prev) => ({ ...prev, password: undefined }));
                }
              }}
              required
              autoComplete="new-password"
              label="New Password"
              helperText="Minimum 10 characters"
              error={errors.password}
              disabled={isLoading}
            />

            <AuthInput
              type="password"
              name="confirmPassword"
              placeholder="Confirm new password"
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (errors.confirmPassword) {
                  setErrors((prev) => ({
                    ...prev,
                    confirmPassword: undefined,
                  }));
                }
              }}
              required
              autoComplete="new-password"
              label="Confirm Password"
              error={errors.confirmPassword}
              disabled={isLoading}
            />

            {errors.general && (
              <p role="alert" className="text-status-danger text-sm font-medium">
                {errors.general}
              </p>
            )}

            <AuthButton
              type="submit"
              loading={isLoading}
              disabled={isLoading}
              variant="primary"
              className="mt-2"
            >
              <KeyRound className="w-4 h-4" />
              <span>{isLoading ? "Resetting..." : "Update Password"}</span>
            </AuthButton>
          </form>
        </AuthCard>
      )}
    </AuthLayout>
  );
};

export default ResetPasswordPage;
