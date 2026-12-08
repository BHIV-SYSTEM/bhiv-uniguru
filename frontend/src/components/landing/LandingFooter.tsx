import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import BHI from "../../assets/blackhole-logo.png";
import { Button } from "../ui";
import { UniGuruLogoLockup } from "../brand/UniGuruBrandMark";

interface LandingFooterProps {
  onStartLearning: () => void;
  isLoggedIn: boolean;
  L: (en: string, hi: string, mr: string) => string;
}

export const LandingFooter: React.FC<LandingFooterProps> = ({
  onStartLearning,
  isLoggedIn,
  L,
}) => {
  return (
    <footer className="border-t border-line-subtle glass-surface">
      {/* CTA Band */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16">
        <div className="rounded-2xl border border-blue-500/25 bg-gradient-to-r from-blue-600/12 via-cyan-500/10 to-violet-600/12 p-6 sm:p-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <h2 className="text-xl sm:text-2xl font-bold text-ink">
              {L(
                "Ready to build your personal AI Guru?",
                "अपना व्यक्तिगत एआई गुरु बनाने के लिए तैयार हैं?",
                "तुमचा वैयक्तिक एआय गुरु तयार करण्यासाठी सज्ज आहात का?"
              )}
            </h2>
            <p className="text-sm text-ink-secondary leading-relaxed">
              {L(
                "Start studying with cited explanations, multilingual support, and classical Sanskrit depth.",
                "संदर्भित व्याख्याओं, बहुभाषी समर्थन और संस्कृत ज्ञान के साथ अध्ययन शुरू करें।",
                "प्रमाणित स्पष्टीकरणे, बहुभाषिक सहाय्य आणि संस्कृत ज्ञानासह अभ्यास सुरू करा."
              )}
            </p>
          </div>
          <Button
            variant="primary"
            size="lg"
            onClick={onStartLearning}
            rightIcon={<ArrowRight className="w-4 h-4" />}
          >
            {isLoggedIn
              ? L("Go to Workspace", "वर्कस्पेस पर जाएं", "वर्कस्पेसवर जा")
              : L("Get Started Free", "मुफ़्त शुरू करें", "मोफत सुरू करा")}
          </Button>
        </div>

        {/* Footer Links Grid */}
        <div className="mt-12 pt-8 border-t border-line-subtle grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 text-sm">
          <div className="space-y-3">
            <UniGuruLogoLockup size="sm" subtitle="AI Learning Platform" />
            <p className="text-xs text-ink-secondary leading-relaxed max-w-xs">
              Personal AI mentorship, evidence-grounded study tools, and
              Pāṇinian Sanskrit intelligence.
            </p>
          </div>

          <div className="space-y-2.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Platform
            </div>
            <ul className="space-y-2 text-ink-secondary">
              <li>
                <a href="#features" className="hover:text-ink transition-colors">
                  Features
                </a>
              </li>
              <li>
                <a href="#gurus" className="hover:text-ink transition-colors">
                  AI Gurus
                </a>
              </li>
              <li>
                <a href="#sanskrit" className="hover:text-ink transition-colors">
                  Sanskrit Studio
                </a>
              </li>
              <li>
                <Link to="/about" className="hover:text-ink transition-colors">
                  About UniGuru
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-2.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Account
            </div>
            <ul className="space-y-2 text-ink-secondary">
              <li>
                <Link to="/login" className="hover:text-ink transition-colors">
                  Sign In
                </Link>
              </li>
              <li>
                <Link to="/signup" className="hover:text-ink transition-colors">
                  Create Account
                </Link>
              </li>
              <li>
                <Link
                  to="/forgot-password"
                  className="hover:text-ink transition-colors"
                >
                  Reset Password
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Crafted By
            </div>
            <a
              href="https://blackholeinfiverse.com/"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-3 rounded-xl border border-line-subtle bg-surface px-3 py-2 hover:border-accent/40 transition-colors"
            >
              <img src={BHI} alt="BlackHole Infiverse" className="h-7 w-auto" />
              <span className="text-xs font-medium text-ink-secondary">
                BlackHole Infiverse
              </span>
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
};
