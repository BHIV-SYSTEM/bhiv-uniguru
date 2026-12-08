import React from "react";
import { ArrowRight, Play, Sparkles, CheckCircle2 } from "lucide-react";
import { Badge, Button } from "../ui";
import { LotusGeometryPattern } from "../brand/UniGuruBrandMark";
import { HeroInteractivePreview } from "./HeroInteractivePreview";

interface HeroSectionProps {
  onStartLearning: () => void;
  onExploreFeatures: () => void;
  isLoggedIn: boolean;
  L: (en: string, hi: string, mr: string) => string;
}

export const HeroSection: React.FC<HeroSectionProps> = ({
  onStartLearning,
  onExploreFeatures,
  isLoggedIn,
  L,
}) => {
  return (
    <section className="relative overflow-hidden pt-24 sm:pt-28 pb-16 sm:pb-24">
      {/* Subtle architectural watermark + aurora glow */}
      <div className="absolute -top-24 left-1/2 -translate-x-1/2 w-[760px] h-[760px] text-blue-500/20 dark:text-cyan-400/20 pointer-events-none">
        <LotusGeometryPattern className="w-full h-full" />
      </div>

      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left Copy Column */}
          <div className="lg:col-span-6 space-y-6 text-center lg:text-left relative">
            {/* Soft animated glow behind headline */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-6 left-1/2 lg:left-1/3 -translate-x-1/2 w-[420px] h-[200px] rounded-full blur-[80px] opacity-55"
              style={{
                background:
                  "linear-gradient(120deg, rgba(37,99,235,0.28), rgba(6,182,212,0.28), rgba(124,58,237,0.24), rgba(236,72,153,0.18))",
              }}
            />

            <div className="relative flex justify-center lg:justify-start">
              <Badge variant="cyan" size="md" className="gap-2">
                <Sparkles className="w-3.5 h-3.5" />
                <span>
                  {L(
                    "Next-Gen AI Learning Studio",
                    "आधुनिक एआई लर्निंग स्टूडियो",
                    "आधुनिक एआय लर्निंग स्टुडिओ"
                  )}
                </span>
              </Badge>
            </div>

            <h1 className="relative text-3xl sm:text-5xl font-bold tracking-tight text-ink leading-[1.12]">
              <span className="aurora-text">
                {L("Hello, Welcome to UniGuru", "यूनिगुरु में आपका स्वागत है", "युनिगुरूमध्ये आपले स्वागत आहे")}
              </span>
              <span className="block mt-2 text-2xl sm:text-4xl font-semibold text-ink">
                {L(
                  "Learn with Personal AI Gurus grounded in verified knowledge.",
                  "प्रमाणित ज्ञान पर आधारित व्यक्तिगत एआई गुरुओं के साथ सीखें।",
                  "अस्सल ज्ञानावर आधारित वैयक्तिक एआय गुरूंसोबत शिका."
                )}
              </span>
            </h1>

            <p className="relative text-base sm:text-lg text-ink-secondary max-w-2xl mx-auto lg:mx-0 leading-relaxed">
              {L(
                "Your intelligent companion for learning, discovery and creativity. Create specialized AI mentors, explore documents with RAG citations, converse using voice, and decode Sanskrit epistemology.",
                "सीखने, खोज और रचनात्मकता के लिए आपका बुद्धिमान साथी। विशेषज्ञ एआई मेंटर्स बनाएं, RAG संदर्भों के साथ दस्तावेज़ समझें और संस्कृत ज्ञान को डिकोड करें।",
                "शिकणे, शोध आणि सर्जनशीलतेसाठी तुमचा बुद्धिमान सोबती. तज्ज्ञ एआय गुरु तयार करा, RAG संदर्भांसह दस्तऐवज अभ्यासा आणि संस्कृत ज्ञान उलगडा."
              )}
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="relative flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-3.5 pt-1">
              <Button
                variant="primary"
                size="lg"
                onClick={onStartLearning}
                rightIcon={<ArrowRight className="w-4 h-4" />}
                className="w-full sm:w-auto px-7"
              >
                {isLoggedIn
                  ? L("Open AI Workspace", "वर्कस्पेस खोलें", "वर्कस्पेस उघडा")
                  : L("Start Learning", "सीखना शुरू करें", "शिकणे सुरू करा")}
              </Button>

              <Button
                variant="outline"
                size="lg"
                onClick={onExploreFeatures}
                leftIcon={<Play className="w-4 h-4 text-accent-cyan" />}
                className="w-full sm:w-auto px-6"
              >
                {L("Explore UniGuru", "UniGuru देखें", "UniGuru पहा")}
              </Button>
            </div>

            {/* Verified Capability Bullets */}
            <div className="relative grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-3 text-xs sm:text-sm text-ink-secondary max-w-xl mx-auto lg:mx-0">
              <div className="flex items-center justify-center lg:justify-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-accent-cyan shrink-0" />
                <span>
                  {L(
                    "Custom Roleplay AI Mentors",
                    "कस्टम रोलप्ले एआई मेंटर्स",
                    "कस्टम रोलप्ले एआय गुरु"
                  )}
                </span>
              </div>
              <div className="flex items-center justify-center lg:justify-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-accent-teal shrink-0" />
                <span>
                  {L(
                    "Source-backed Sanskrit analysis",
                    "स्रोत-आधारित संस्कृत विश्लेषण",
                    "स्रोत-आधारित संस्कृत विश्लेषण"
                  )}
                </span>
              </div>
              <div className="flex items-center justify-center lg:justify-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-accent shrink-0" />
                <span>
                  {L(
                    "PDF, Image OCR & RAG Citations",
                    "PDF, OCR और RAG संदर्भ",
                    "PDF, OCR आणि RAG संदर्भ"
                  )}
                </span>
              </div>
              <div className="flex items-center justify-center lg:justify-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-accent-violet shrink-0" />
                <span>
                  {L(
                    "English, हिंदी & मराठी Support",
                    "English, हिंदी और मराठी सपोर्ट",
                    "English, हिंदी आणि मराठी सहाय्य"
                  )}
                </span>
              </div>
            </div>
          </div>

          {/* Right Centerpiece Column */}
          <div className="lg:col-span-6">
            <HeroInteractivePreview />
          </div>
        </div>
      </div>
    </section>
  );
};
