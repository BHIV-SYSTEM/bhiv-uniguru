import React from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Check, Download, Heart, Trash2, AlertTriangle } from "lucide-react";
import BubblyButton from "./BubblyButton";

const BubblyButtonDemo: React.FC = () => {
  const navigate = useNavigate();

  return (
    <main className="relative z-10 max-w-5xl mx-auto px-4 sm:px-6 pt-24 pb-20">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-ink">
            Button Component Showcase
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Interactive states and accessible variants aligned with the UniGuru theme.
          </p>
        </div>
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-line-subtle bg-surface px-4 py-2 text-sm font-medium text-ink hover:bg-surface-muted transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back Home</span>
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Primary</h2>
          <div className="space-y-3">
            <BubblyButton variant="primary">Click Me</BubblyButton>
            <BubblyButton variant="primary" className="w-full">
              Full Width
            </BubblyButton>
            <BubblyButton variant="primary">
              <Heart className="w-4 h-4 mr-2 inline" />
              With Icon
            </BubblyButton>
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Secondary</h2>
          <div className="space-y-3">
            <BubblyButton variant="secondary">Sign Up</BubblyButton>
            <BubblyButton variant="secondary" className="w-full">
              Get Started
            </BubblyButton>
            <BubblyButton variant="secondary">
              <Download className="w-4 h-4 mr-2 inline" />
              Download
            </BubblyButton>
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Success</h2>
          <div className="space-y-3">
            <BubblyButton variant="success">Save Changes</BubblyButton>
            <BubblyButton variant="success" className="w-full">
              Complete
            </BubblyButton>
            <BubblyButton variant="success">
              <Check className="w-4 h-4 mr-2 inline" />
              Confirm
            </BubblyButton>
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Warning</h2>
          <div className="space-y-3">
            <BubblyButton variant="warning">Proceed</BubblyButton>
            <BubblyButton variant="warning" className="w-full">
              Update Now
            </BubblyButton>
            <BubblyButton variant="warning">
              <AlertTriangle className="w-4 h-4 mr-2 inline" />
              Warning
            </BubblyButton>
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Danger</h2>
          <div className="space-y-3">
            <BubblyButton variant="danger">Delete</BubblyButton>
            <BubblyButton variant="danger" className="w-full">
              Remove All
            </BubblyButton>
            <BubblyButton variant="danger">
              <Trash2 className="w-4 h-4 mr-2 inline" />
              Delete Forever
            </BubblyButton>
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface p-6 shadow-saas-sm">
          <h2 className="text-base font-semibold text-ink mb-4">Disabled</h2>
          <div className="space-y-3">
            <BubblyButton variant="primary" disabled>
              Disabled Primary
            </BubblyButton>
            <BubblyButton variant="secondary" disabled>
              Disabled Secondary
            </BubblyButton>
            <BubblyButton variant="success" disabled>
              Disabled Success
            </BubblyButton>
          </div>
        </div>
      </div>
    </main>
  );
};

export default BubblyButtonDemo;
