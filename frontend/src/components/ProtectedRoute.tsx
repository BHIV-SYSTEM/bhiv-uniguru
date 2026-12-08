import React, { useEffect } from "react";
import { Navigate, useLocation } from "react-router-dom";
import LoadingSpinner from "./LoadingSpinner";
import StarsCanvas from "./StarBackground";
import { useAuth } from "../context/AuthContext";
import { toast } from "react-hot-toast";

interface ProtectedRouteProps {
  children: React.ReactNode;
  isLoggedIn: boolean;
}

const RedirectToLogin: React.FC = () => {
  const location = useLocation();

  useEffect(() => {
    toast.error("Please sign in to access this page.", { id: "auth-required" });
  }, []);

  const fromPath = `${location.pathname}${location.search}`;
  return <Navigate to="/login" state={{ from: fromPath }} replace />;
};

const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children, isLoggedIn }) => {
  const { isAuthLoading } = useAuth();

  if (isAuthLoading) {
    return (
      <div className="fixed inset-0 z-50 bg-canvas">
        <div className="fixed inset-0 z-0">
          <StarsCanvas />
        </div>
        <div className="relative z-10 flex items-center justify-center min-h-[100dvh]">
          <div className="bg-surface rounded-xl p-8 border border-line-subtle shadow-saas-md">
            <LoadingSpinner
              size="large"
              variant="default"
              text="Verifying session…"
            />
          </div>
        </div>
      </div>
    );
  }

  if (!isLoggedIn) {
    return <RedirectToLogin />;
  }

  return <>{children}</>;
};

export default ProtectedRoute;
