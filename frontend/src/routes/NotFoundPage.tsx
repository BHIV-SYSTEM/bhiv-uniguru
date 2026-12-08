import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Compass, Home, HelpCircle, MessageSquare } from "lucide-react";
import {
  LotusGeometryPattern,
  UniGuruLogoLockup,
} from "../components/brand/UniGuruBrandMark";
import StarsCanvas from "../components/StarBackground";
import { Badge, Button } from "../components/ui";
import { useAuth } from "../context/AuthContext";

const NotFoundPage: React.FC = () => {
  const navigate = useNavigate();
  const { isLoggedIn } = useAuth();

  const tips = [
    "Check the URL spelling for extra characters or typos.",
    "Return to the UniGuru home page to browse available workspaces.",
    "Sign in to access protected tools like Sanskrit Decoder and Chat.",
    "Use the quick navigation links below to jump directly back in.",
  ];

  const quickLinks = [
    { label: "Home", path: "/" },
    { label: isLoggedIn ? "Chat Workspace" : "Sign In", path: isLoggedIn ? "/chatpage" : "/login" },
    { label: "Login", path: "/login" },
    { label: "Sign Up", path: "/signup" },
  ];

  return (
    <div className="relative min-h-screen bg-canvas text-ink flex items-center justify-center px-4 py-12 transition-colors duration-200">
      <div className="fixed inset-0 z-0 pointer-events-none">
        <StarsCanvas />
      </div>

      <div className="relative z-10 w-full max-w-2xl rounded-2xl border border-line-subtle glass-surface p-6 sm:p-10 shadow-saas-lg overflow-hidden">
        <div className="pointer-events-none absolute -right-12 -top-12 opacity-25">
          <LotusGeometryPattern className="w-56 h-56 text-accent-cyan" />
        </div>

        <div className="relative flex flex-col items-center text-center">
          <UniGuruLogoLockup size="sm" />

          <Badge variant="cyan" size="sm" className="mt-6 gap-1.5">
            <Compass className="w-3.5 h-3.5" />
            <span>Error 404</span>
          </Badge>

          <h1 className="mt-4 text-4xl sm:text-5xl font-bold tracking-tight text-ink">
            Page not found
          </h1>
          <p className="mt-3 max-w-md text-sm sm:text-base text-ink-secondary leading-relaxed">
            The path you requested could not be found in UniGuru. Let&apos;s guide
            you back to your workspace.
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Button
              variant="primary"
              size="md"
              leftIcon={<Home className="w-4 h-4" />}
              onClick={() => navigate("/")}
            >
              Go Home
            </Button>

            <Button
              variant="outline"
              size="md"
              leftIcon={<ArrowLeft className="w-4 h-4" />}
              onClick={() => navigate(-1)}
            >
              Go Back
            </Button>
          </div>
        </div>

        <div className="relative mt-8 grid grid-cols-1 sm:grid-cols-2 gap-4 pt-6 border-t border-line-subtle">
          <div className="rounded-xl border border-line-subtle bg-surface-subtle p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-ink mb-2.5">
              <HelpCircle className="w-4 h-4 text-accent-cyan" />
              <span>Need Help</span>
            </div>
            <ul className="space-y-1.5 text-xs text-ink-secondary leading-relaxed">
              {tips.map((tip) => (
                <li key={tip} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1 w-1 rounded-full bg-accent-cyan shrink-0" />
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-line-subtle bg-surface-subtle p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-ink mb-2.5">
              <MessageSquare className="w-4 h-4 text-accent" />
              <span>Quick Navigation</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {quickLinks.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => navigate(item.path)}
                  className="rounded-xl border border-line-subtle bg-surface px-3 py-2 text-xs font-medium text-ink hover:border-accent/45 hover:text-accent transition-colors text-left"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default NotFoundPage;
