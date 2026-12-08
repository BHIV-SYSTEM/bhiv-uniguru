import React from "react";
import { Link } from "react-router-dom";
import Signupbox from "../components/Signupbox";
import { AuthLayout } from "../components/auth/AuthLayout";

const SignupPage: React.FC = () => {
  return (
    <AuthLayout
      badgeText="Start Your Learning Studio"
      headline="Build AI mentors tailored to every subject you study."
      description="From mathematics and software architecture to Pāṇinian Sanskrit epistemology, customize your mentors and study grounded sources."
      footer={
        <div className="space-y-1.5 text-sm text-ink-secondary">
          <p>
            Already have an account?{" "}
            <Link
              to="/login"
              className="font-semibold text-accent hover:underline"
            >
              Sign in here
            </Link>
          </p>
          <p>
            <Link
              to="/forgot-password"
              className="text-xs text-ink-muted hover:text-ink hover:underline"
            >
              Forgot your password?
            </Link>
          </p>
        </div>
      }
    >
      <Signupbox />
    </AuthLayout>
  );
};

export default SignupPage;
