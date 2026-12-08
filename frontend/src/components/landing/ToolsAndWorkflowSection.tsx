import React from "react";
import {
  UserPlus,
  MessageSquareText,
  Compass,
  FileText,
  ScanText,
  Volume2,
  Languages,
} from "lucide-react";
import { Badge, Card } from "../ui";

const WORKFLOW_STEPS = [
  {
    icon: UserPlus,
    step: "Step 01",
    title: "Create or Pick Your AI Guru",
    desc: "Sign in with email or Google OAuth and configure a mentor by name, subject, and teaching style.",
    gradient: "from-blue-600 to-cyan-500",
  },
  {
    icon: MessageSquareText,
    step: "Step 02",
    title: "Learn with Documents, Voice & Markdown",
    desc: "Ask questions, attach PDFs or images for OCR/RAG analysis, render LaTeX equations, or converse via voice.",
    gradient: "from-violet-600 to-blue-500",
  },
  {
    icon: Compass,
    step: "Step 03",
    title: "Inspect Citations & Decode Concepts",
    desc: "Verify retrieved chunks in chat or switch into the Sanskrit Decoder studio for deeper canonical lineage.",
    gradient: "from-teal-500 to-sky-500",
  },
];

const TOOLS_HIGHLIGHTS = [
  {
    icon: Languages,
    name: "Sanskrit Knowledge Decoder",
    status: "Live",
    desc: "Eight analysis stages, supported knowledge layers, and an interactive concept graph.",
  },
  {
    icon: FileText,
    name: "Session Document & PDF RAG",
    status: "Live",
    desc: "Upload PDFs, DOCX, TXT, or Markdown to ground your Guru in your syllabus.",
  },
  {
    icon: ScanText,
    name: "Image Text OCR Scanner",
    status: "Live",
    desc: "Extract text from handwritten notes or textbook captures in seconds.",
  },
  {
    icon: Volume2,
    name: "Voice Recognition & Vaani Audio",
    status: "Live",
    desc: "Hands-free spoken prompts paired with spoken & Vaani audio playback.",
  },
];

interface ToolsAndWorkflowSectionProps {
  L: (en: string, hi: string, mr: string) => string;
}

export const ToolsAndWorkflowSection: React.FC<
  ToolsAndWorkflowSectionProps
> = ({ L }) => {
  return (
    <section
      id="how-it-works"
      className="py-16 sm:py-24 bg-surface-subtle/60 border-t border-line-subtle"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          {/* How UniGuru Works */}
          <div className="lg:col-span-6 space-y-6">
            <div>
              <Badge variant="accent" size="sm" className="mb-3">
                {L("How It Works", "कैसे काम करता है", "हे कसे कार्य करते")}
              </Badge>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
                {L(
                  "From curiosity to mastery in three calm steps.",
                  "जिज्ञासा से निपुणता तक तीन आसान चरणों में।",
                  "कुतूहलापासून प्रभुत्वापर्यंत तीन सोप्या टप्प्यांत."
                )}
              </h2>
            </div>

            <div className="space-y-4">
              {WORKFLOW_STEPS.map((item) => {
                const Icon = item.icon;
                return (
                  <Card key={item.step} padding="md" variant="interactive" className="flex gap-4">
                    <div
                      className={`w-10 h-10 rounded-xl bg-gradient-to-br ${item.gradient} text-white flex items-center justify-center shrink-0 shadow-saas-sm`}
                    >
                      <Icon className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-[11px] font-mono uppercase tracking-wider text-accent-cyan font-semibold">
                        {item.step}
                      </div>
                      <h3 className="text-base font-semibold text-ink mt-0.5">
                        {item.title}
                      </h3>
                      <p className="text-sm text-ink-secondary mt-1 leading-relaxed">
                        {item.desc}
                      </p>
                    </div>
                  </Card>
                );
              })}
            </div>
          </div>

          {/* Integrated Learning Tools Showcase */}
          <div className="lg:col-span-6 space-y-6">
            <div>
              <Badge variant="cyan" size="sm" className="mb-3">
                {L("Learning Toolkit", "लर्निंग टूल्स", "लर्निंग टूल्स")}
              </Badge>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
                {L(
                  "Purpose-built tools inside your study flow.",
                  "आपके अध्ययन के लिए विशेष रूप से निर्मित उपकरण।",
                  "तुमच्या अभ्यासासाठी खास तयार केलेली साधने."
                )}
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {TOOLS_HIGHLIGHTS.map((tool) => {
                const Icon = tool.icon;
                return (
                  <Card
                    key={tool.name}
                    padding="md"
                    variant="interactive"
                    className="flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-3">
                        <div className="w-9 h-9 rounded-xl bg-accent-soft flex items-center justify-center text-accent-cyan">
                          <Icon className="w-4 h-4" />
                        </div>
                        <Badge variant="success" size="sm">
                          {tool.status}
                        </Badge>
                      </div>
                      <h3 className="text-sm font-semibold text-ink">
                        {tool.name}
                      </h3>
                      <p className="text-xs text-ink-secondary mt-1.5 leading-relaxed">
                        {tool.desc}
                      </p>
                    </div>
                  </Card>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
