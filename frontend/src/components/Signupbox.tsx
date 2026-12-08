import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle } from "lucide-react";
import { toast } from "react-hot-toast";
import AuthCard from "./AuthCard";
import AuthInput from "./AuthInput";
import AuthButton from "./AuthButton";
import GoogleOAuthProduction from "./GoogleOAuthProduction";
import { signupUser } from "../helpers/api-communicator";
import { useAuth } from "../context/AuthContext";

type FormData = {
  name: string;
  email: string;
  password: string;
};

interface FieldErrors {
  name?: string;
  email?: string;
  password?: string;
  general?: string;
}

function evaluatePasswordStrength(password: string): {
  score: number;
  label: string;
  colorClass: string;
} {
  if (!password) {
    return { score: 0, label: "", colorClass: "bg-line-subtle" };
  }

  let points = 0;
  if (password.length >= 8) points += 1;
  if (password.length >= 10) points += 1;
  if (/[A-Z]/.test(password) && /[a-z]/.test(password)) points += 1;
  if (/\d/.test(password)) points += 1;
  if (/[^A-Za-z0-9]/.test(password)) points += 1;

  if (points <= 1) {
    return { score: 1, label: "Weak", colorClass: "bg-status-danger" };
  }
  if (points === 2) {
    return { score: 2, label: "Fair", colorClass: "bg-status-warning" };
  }
  if (points === 3 || points === 4) {
    return { score: 3, label: "Good", colorClass: "bg-accent" };
  }
  return { score: 4, label: "Strong", colorClass: "bg-status-success" };
}

const Signupbox: React.FC = () => {
  const navigate = useNavigate();
  const { googleLogin } = useAuth();
  const [formData, setFormData] = useState<FormData>({
    name: "",
    email: "",
    password: "",
  });

  const [errors, setErrors] = useState<FieldErrors>({});
  const [isLoading, setIsLoading] = useState(false);

  const strength = useMemo(
    () => evaluatePasswordStrength(formData.password),
    [formData.password]
  );

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData({ ...formData, [name]: value });
    if (errors[name as keyof FieldErrors] || errors.general) {
      setErrors((prev) => ({ ...prev, [name]: undefined, general: undefined }));
    }
  };

  const validateForm = (): boolean => {
    const newErrors: FieldErrors = {};

    if (!formData.name.trim()) {
      newErrors.name = "Name is required";
    } else if (formData.name.trim().length < 2) {
      newErrors.name = "Name must be at least 2 characters";
    }

    if (!formData.email.trim()) {
      newErrors.email = "Email is required";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = "Please enter a valid email address";
    }

    if (!formData.password) {
      newErrors.password = "Password is required";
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
      toast.loading("Creating your account...", { id: "signup" });

      const response = await signupUser(
        formData.name,
        formData.email,
        formData.password
      );

      if (response.success) {
        if (response.requires_email_verification) {
          toast.success(
            "Account created. Please verify your email from the inbox, then login.",
            { id: "signup", duration: 4500 }
          );
        } else {
          toast.success(
            "Account created successfully! Please login to continue.",
            { id: "signup" }
          );
        }
        setFormData({ name: "", email: "", password: "" });
        setTimeout(() => {
          navigate("/login");
        }, 1200);
      }
    } catch (error: unknown) {
      const errorMessage =
        error instanceof Error
          ? error.message
          : "Signup failed. Please try again.";

      if (errorMessage.toLowerCase().includes("email")) {
        setErrors({ email: errorMessage });
      } else if (errorMessage.toLowerCase().includes("password")) {
        setErrors({ password: errorMessage });
      } else if (errorMessage.toLowerCase().includes("name")) {
        setErrors({ name: errorMessage });
      } else {
        setErrors({ general: errorMessage });
      }

      toast.error(errorMessage, { id: "signup" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleSuccess = async (credential: string) => {
    setIsLoading(true);
    setErrors({});
    toast.loading("Creating account with Google...", { id: "google-signup" });

    try {
      await googleLogin(credential);
      toast.success("Welcome to UniGuru! Redirecting to workspace...", {
        id: "google-signup",
      });
      navigate("/chatpage");
    } catch (err) {
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Google sign-up failed. Please try again.";
      setErrors({ general: errorMessage });
      toast.error(errorMessage, { id: "google-signup" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleError = () => {
    toast.error("Google authentication failed. Please try again.", {
      id: "google-signup",
    });
  };

  return (
    <AuthCard
      title="Create your account"
      subtitle="Build specialized AI Gurus and explore verified study tools."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {errors.general && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-status-danger/30 bg-status-danger-soft px-3.5 py-3 text-xs sm:text-sm text-status-danger"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <p className="font-medium leading-relaxed">{errors.general}</p>
          </div>
        )}

        <AuthInput
          type="text"
          name="name"
          placeholder="Your full name"
          value={formData.name}
          onChange={handleChange}
          required
          autoComplete="name"
          label="Full Name"
          error={errors.name}
          disabled={isLoading}
        />

        <AuthInput
          type="email"
          name="email"
          placeholder="you@example.com"
          value={formData.email}
          onChange={handleChange}
          required
          autoComplete="email"
          label="Email"
          error={errors.email}
          disabled={isLoading}
        />

        <div className="space-y-2">
          <AuthInput
            type="password"
            name="password"
            placeholder="Create a password"
            value={formData.password}
            onChange={handleChange}
            required
            autoComplete="new-password"
            label="Password"
            helperText="Use at least 10 characters with uppercase, lowercase, numbers, and symbols."
            error={errors.password}
            disabled={isLoading}
          />

          {/* Password Strength Indicator */}
          {formData.password.length > 0 && (
            <div className="space-y-1.5" aria-live="polite">
              <div className="grid grid-cols-4 gap-1.5">
                {[1, 2, 3, 4].map((step) => (
                  <span
                    key={step}
                    className={`h-1.5 rounded-full transition-colors ${
                      strength.score >= step
                        ? strength.colorClass
                        : "bg-surface-muted"
                    }`}
                  />
                ))}
              </div>
              <div className="flex items-center justify-between text-[11px] text-ink-muted">
                <span>Password strength</span>
                <span className="font-medium text-ink">{strength.label}</span>
              </div>
            </div>
          )}
        </div>

        <AuthButton
          type="submit"
          loading={isLoading}
          disabled={isLoading}
          variant="primary"
          className="mt-2"
        >
          {isLoading ? "Creating Account..." : "Create Account"}
        </AuthButton>

        {/* Divider */}
        <div className="relative flex items-center py-2">
          <div className="flex-1 border-t border-line-subtle" />
          <span className="px-3 text-xs font-medium uppercase tracking-wider text-ink-muted">
            or sign up with
          </span>
          <div className="flex-1 border-t border-line-subtle" />
        </div>

        {/* Google Signup */}
        <GoogleOAuthProduction
          onSuccess={handleGoogleSuccess}
          onError={handleGoogleError}
          disabled={isLoading}
          text="Continue with Google"
          className="w-full"
        />
      </form>
    </AuthCard>
  );
};

export default Signupbox;
