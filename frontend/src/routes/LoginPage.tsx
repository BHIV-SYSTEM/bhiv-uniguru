import React from "react";
import { Link } from "react-router-dom";
import Loginbox from "../components/Loginbox";
import { AuthLayout } from "../components/auth/AuthLayout";

const LoginPage: React.FC = () => {
  return (
    <AuthLayout
      badgeText="Welcome Back to UniGuru"
      headline="Resume learning with your personal AI Gurus."
      description="Pick up active conversations, review retrieved citations, and switch effortlessly between subjects and languages."
      footer={
        <p className="text-sm text-ink-secondary">
          Don&apos;t have an account?{" "}
          <Link
            to="/signup"
            className="font-semibold text-accent hover:underline"
          >
            Create one free
          </Link>
        </p>
      }
    >
      <Loginbox onLoginSuccess={() => {}} />
    </AuthLayout>
  );
};

export default LoginPage;
