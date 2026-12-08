import React, { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Check, GraduationCap, Sparkles, User } from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "../context/AuthContext";
import { useGuru } from "../context/GuruContext";
import { createCustomGuru } from "../helpers/api-communicator";
import { Badge, Button, Card, Input, Textarea } from "./ui";

interface GuruOnboardingProps {
  onComplete: () => void;
}

interface GuruFormData {
  name: string;
  subject: string;
  description: string;
}

const GuruOnboarding: React.FC<GuruOnboardingProps> = ({ onComplete }) => {
  const { user } = useAuth();
  const { addGuru, selectGuru, refreshGurus } = useGuru();
  const [currentStep, setCurrentStep] = useState(0);
  const [formData, setFormData] = useState<GuruFormData>({
    name: "",
    subject: "",
    description: "",
  });
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    setCurrentStep(0);
    setFormData({ name: "", subject: "", description: "" });
    setIsCreating(false);
  }, []);

  const steps = [
    {
      id: "welcome",
      title: "Welcome to UniGuru",
      subtitle: "Create your first personalized AI Guru",
      icon: Sparkles,
    },
    {
      id: "name",
      title: "Name Your Guru",
      subtitle: "Give your AI mentor a clear, memorable identity",
      icon: User,
    },
    {
      id: "subject",
      title: "Choose Specialization",
      subtitle: "What discipline or domain should your Guru focus on?",
      icon: GraduationCap,
    },
    {
      id: "description",
      title: "Teaching Style",
      subtitle: "Describe how your Guru should guide your learning",
      icon: Sparkles,
    },
  ];

  const handleNext = () => {
    if (currentStep < steps.length - 1) setCurrentStep(currentStep + 1);
  };

  const handlePrevious = () => {
    if (currentStep > 0) setCurrentStep(currentStep - 1);
  };

  const isStepValid = (step: number): boolean => {
    switch (step) {
      case 1:
        return formData.name.trim().length > 0;
      case 2:
        return formData.subject.trim().length > 0;
      case 3:
        return formData.description.trim().length > 0;
      default:
        return true;
    }
  };

  const handleCreateGuru = async () => {
    if (
      !formData.name.trim() ||
      !formData.subject.trim() ||
      !formData.description.trim()
    ) {
      toast.error("Please fill in all fields");
      return;
    }

    setIsCreating(true);
    toast.loading("Creating your first guru...", {
      id: "create-guru-onboarding",
    });

    try {
      const newGuruResponse = await createCustomGuru(
        user?.id || "",
        formData.name.trim(),
        formData.subject.trim(),
        formData.description.trim()
      );

      const newGuru = {
        id:
          newGuruResponse.chatbot?._id ||
          newGuruResponse.guru?.id ||
          newGuruResponse.id,
        name: newGuruResponse.chatbot?.name || formData.name.trim(),
        subject: newGuruResponse.chatbot?.subject || formData.subject.trim(),
        description:
          newGuruResponse.chatbot?.description || formData.description.trim(),
        userid: user?.id || "",
      };

      addGuru(newGuru);
      selectGuru(newGuru);

      try {
        await refreshGurus();
      } catch (refreshError) {
        console.warn("Could not refresh guru list immediately:", refreshError);
      }

      toast.success("Your Guru is ready! Start discovering.", {
        id: "create-guru-onboarding",
      });

      try {
        localStorage.setItem("guruOnboardingDismissed", "true");
      } catch {
        // Ignore storage errors
      }

      onComplete();
    } catch (error) {
      console.error("Error creating guru:", error);
      toast.error("Failed to create guru. Please try again.", {
        id: "create-guru-onboarding",
      });
    } finally {
      setIsCreating(false);
    }
  };

  const currentStepData = steps[currentStep];
  const StepIcon = currentStepData.icon;
  const progressPct = Math.round(((currentStep + 1) / steps.length) * 100);

  return (
    <div className="flex-1 flex items-center justify-center p-4 sm:p-6 overflow-y-auto">
      <div className="w-full max-w-xl space-y-5">
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-ink-muted">
            <span>
              Step {currentStep + 1} of {steps.length}
            </span>
            <span>{progressPct}% Complete</span>
          </div>
          <div className="w-full h-1.5 rounded-full bg-surface-muted overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-blue-600 via-cyan-500 to-violet-600 transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>

        <Card variant="elevated" padding="none" className="overflow-hidden">
          <div className="px-6 pt-6 pb-5 border-b border-line-subtle bg-gradient-to-r from-blue-500/10 via-cyan-500/10 to-violet-500/10 text-center space-y-2">
            <div className="w-12 h-12 mx-auto rounded-2xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white flex items-center justify-center shadow-aurora-glow">
              <StepIcon className="w-5 h-5" />
            </div>
            <Badge variant="cyan" size="sm">
              Personal Mentor Setup
            </Badge>
            <h2 className="text-xl font-bold text-ink">
              {currentStepData.title}
            </h2>
            <p className="text-sm text-ink-secondary">
              {currentStepData.subtitle}
            </p>
          </div>

          <div className="p-6">
            {currentStep === 0 && (
              <div className="space-y-4 text-center">
                <p className="text-sm text-ink-secondary leading-relaxed">
                  Create subject-specific AI Gurus tailored to how you think,
                  study, and verify sources.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-left">
                  <div className="rounded-xl border border-line-subtle bg-surface-subtle p-3.5">
                    <div className="text-xs font-semibold text-accent">
                      Personalized
                    </div>
                    <p className="text-xs text-ink-secondary mt-1">
                      Tailored to your pace and depth.
                    </p>
                  </div>
                  <div className="rounded-xl border border-line-subtle bg-surface-subtle p-3.5">
                    <div className="text-xs font-semibold text-accent-cyan">
                      Source-Backed
                    </div>
                    <p className="text-xs text-ink-secondary mt-1">
                      Attach PDFs, images, and notes.
                    </p>
                  </div>
                  <div className="rounded-xl border border-line-subtle bg-surface-subtle p-3.5">
                    <div className="text-xs font-semibold text-accent-violet">
                      Sanskrit Ready
                    </div>
                    <p className="text-xs text-ink-secondary mt-1">
                      Root-level Indian knowledge insights.
                    </p>
                  </div>
                </div>
              </div>
            )}

            {currentStep === 1 && (
              <Input
                label="Guru Name"
                value={formData.name}
                onChange={(e) =>
                  setFormData({ ...formData, name: e.target.value })
                }
                placeholder="e.g., Mathematics Guru, Coding Mentor, Vedānta Guide"
                helperText="Pick a clear name you will recognize in the selector."
                autoFocus
              />
            )}

            {currentStep === 2 && (
              <Input
                label="Subject or Specialization"
                value={formData.subject}
                onChange={(e) =>
                  setFormData({ ...formData, subject: e.target.value })
                }
                placeholder="e.g., Calculus & Linear Algebra, Python & TypeScript, Sanskrit"
                helperText="Include key subtopics for sharper explanations."
                autoFocus
              />
            )}

            {currentStep === 3 && (
              <Textarea
                label="Teaching Style & Description"
                value={formData.description}
                onChange={(e) =>
                  setFormData({ ...formData, description: e.target.value })
                }
                placeholder="e.g., Explain from first principles with examples, then check my understanding."
                helperText={`Customize how ${formData.name || "your Guru"} teaches ${formData.subject || "this subject"}.`}
                rows={4}
                autoFocus
              />
            )}
          </div>

          <div className="px-6 py-4 border-t border-line-subtle bg-surface-subtle flex items-center justify-between gap-3">
            <Button
              variant="ghost"
              size="sm"
              onClick={handlePrevious}
              disabled={currentStep === 0}
              leftIcon={<ArrowLeft className="w-3.5 h-3.5" />}
            >
              Previous
            </Button>

            <div className="flex items-center gap-1.5">
              {steps.map((_, idx) => (
                <span
                  key={idx}
                  className={`h-1.5 rounded-full transition-all ${
                    idx === currentStep
                      ? "w-5 bg-gradient-to-r from-blue-500 to-cyan-400"
                      : idx < currentStep
                        ? "w-1.5 bg-accent/60"
                        : "w-1.5 bg-line-strong"
                  }`}
                />
              ))}
            </div>

            {currentStep < steps.length - 1 ? (
              <Button
                variant="primary"
                size="sm"
                onClick={handleNext}
                disabled={currentStep > 0 && !isStepValid(currentStep)}
                rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
              >
                Next
              </Button>
            ) : (
              <Button
                variant="primary"
                size="sm"
                loading={isCreating}
                disabled={!isStepValid(currentStep) || isCreating}
                onClick={handleCreateGuru}
                leftIcon={<Check className="w-3.5 h-3.5" />}
              >
                Create Guru
              </Button>
            )}
          </div>
        </Card>

        <div className="text-center">
          <button
            type="button"
            onClick={() => {
              try {
                localStorage.setItem("guruOnboardingDismissed", "true");
              } catch {
                // Ignore storage errors
              }
              onComplete();
            }}
            className="text-xs text-ink-muted hover:text-ink underline transition-colors"
          >
            Skip onboarding (use sidebar presets instead)
          </button>
        </div>
      </div>
    </div>
  );
};

export default GuruOnboarding;
