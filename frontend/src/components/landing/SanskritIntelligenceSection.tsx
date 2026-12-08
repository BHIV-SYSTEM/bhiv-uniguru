import React from "react";
import { GitBranch, Layers, Shield, Network } from "lucide-react";
import { Badge, Button, Card } from "../ui";

const PIPELINE_STAGES = [
  { step: "01", title: "Śabda", desc: "Acoustic & phonetic identity" },
  { step: "02", title: "Dhātu", desc: "Root semantic verb seed" },
  { step: "03", title: "Vyākaraṇa", desc: "Pāṇinian sutra derivation" },
  { step: "04", title: "Nirukta", desc: "Yāska etymology & gloss" },
  { step: "05", title: "Bīja", desc: "Seed resonance & form" },
  { step: "06", title: "Tattva", desc: "Elemental principle" },
  { step: "07", title: "Śakti", desc: "Dynamic operational force" },
  { step: "08", title: "Meaning", desc: "Civilizational definition" },
];

interface SanskritIntelligenceSectionProps {
  onOpenDecoder: () => void;
  L: (en: string, hi: string, mr: string) => string;
}

export const SanskritIntelligenceSection: React.FC<
  SanskritIntelligenceSectionProps
> = ({ onOpenDecoder, L }) => {
  return (
    <section id="sanskrit" className="py-16 sm:py-24 border-t border-line-subtle">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end">
          <div className="lg:col-span-8">
            <Badge variant="cyan" size="sm" className="mb-3">
              {L(
                "Civilizational Epistemology Engine",
                "संस्कृत ज्ञान डिकोडर इंजन",
                "संस्कृत ज्ञान डिकोडर इंजिन"
              )}
            </Badge>
            <h2 className="text-2xl sm:text-4xl font-bold tracking-tight text-ink">
              {L(
                "Sanskrit Intelligence Studio: etymology, grammar, and proof in one graph.",
                "संस्कृत इंटेलिजेंस स्टूडियो: व्याकरण, निरुक्ति और प्रमाण एक साथ।",
                "संस्कृत इंटेलिजन्स स्टुडिओ: व्याकरण, निरुक्ती आणि पुरावे एकाच ठिकाणी."
              )}
            </h2>
            <p className="mt-3 text-base text-ink-secondary max-w-2xl leading-relaxed">
              {L(
                "For concepts with available source records, the decoder presents a structured analysis and shows provenance for supported claims. Missing evidence is not presented as verified.",
                "उपलब्ध स्रोतों वाले शब्दों के लिए डिकोडर संरचित विश्लेषण और स्रोत दिखाता है। जिन दावों के लिए प्रमाण उपलब्ध नहीं हैं, उन्हें सत्यापित नहीं बताया जाता।",
                "स्रोत नोंदी उपलब्ध असलेल्या संकल्पनांसाठी डिकोडर संरचित विश्लेषण व स्रोत दाखवतो. पुरावा नसलेले दावे सत्यापित म्हणून मांडले जात नाहीत."
              )}
            </p>
          </div>
          <div className="lg:col-span-4 flex lg:justify-end">
            <Button variant="primary" size="md" onClick={onOpenDecoder}>
              {L(
                "Explore Sanskrit Decoder",
                "संस्कृत डिकोडर खोलें",
                "संस्कृत डिकोडर पहा"
              )}
            </Button>
          </div>
        </div>

        {/* 8-Stage Pipeline Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
          {PIPELINE_STAGES.map((stage) => (
            <div
              key={stage.step}
              className="rounded-xl border border-line-subtle bg-surface/95 p-3.5 hover:border-accent-cyan/50 hover:-translate-y-0.5 transition-all"
            >
              <div className="text-[11px] font-mono text-accent-cyan font-semibold">
                {stage.step}
              </div>
              <div className="text-sm font-semibold text-ink mt-1">
                {stage.title}
              </div>
              <div className="text-[11px] text-ink-muted mt-1 leading-snug">
                {stage.desc}
              </div>
            </div>
          ))}
        </div>

        {/* 3 Architectural Highlights */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <Card padding="md" variant="interactive" className="flex items-start gap-3.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-600 to-cyan-500 text-white flex items-center justify-center shrink-0">
              <Layers className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-ink">
                Source-backed Knowledge Layers
              </h3>
              <p className="text-xs text-ink-secondary mt-1 leading-relaxed">
                Results include only the layers supported by available concept
                sources, with provenance shown for review.
              </p>
            </div>
          </Card>

          <Card padding="md" variant="interactive" className="flex items-start gap-3.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-teal-500 to-sky-500 text-white flex items-center justify-center shrink-0">
              <Shield className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-ink">
                Canonical Source Classification
              </h3>
              <p className="text-xs text-ink-secondary mt-1 leading-relaxed">
                Distinguishes primary canon (Veda, Upaniṣad, Gītā, Pāṇini) from
                commentary and derived claims.
              </p>
            </div>
          </Card>

          <Card padding="md" variant="interactive" className="flex items-start gap-3.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white flex items-center justify-center shrink-0">
              <Network className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-ink flex items-center gap-1.5">
                Concept Knowledge Graph
                <GitBranch className="w-3.5 h-3.5 text-accent-violet" />
              </h3>
              <p className="text-xs text-ink-secondary mt-1 leading-relaxed">
                Traverse connected Kośas, Śāstras, Vidyās, and Bīja nodes
                visually via interactive graph traversal.
              </p>
            </div>
          </Card>
        </div>
      </div>
    </section>
  );
};
