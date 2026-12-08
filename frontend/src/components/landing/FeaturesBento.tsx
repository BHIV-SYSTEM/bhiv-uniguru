import React from "react";
import {
  BrainCircuit,
  FileSearch,
  Languages,
  Mic2,
  BookOpenCheck,
  Sparkles,
} from "lucide-react";
import { Card, Badge } from "../ui";

interface FeaturesBentoProps {
  L: (en: string, hi: string, mr: string) => string;
}

export const FeaturesBento: React.FC<FeaturesBentoProps> = ({ L }) => {
  return (
    <section id="features" className="py-16 sm:py-24 border-t border-line-subtle">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-12">
          <Badge variant="accent" size="sm" className="mb-3">
            {L("Platform Capabilities", "प्लेटफ़ॉर्म क्षमताएं", "प्लॅटफॉर्म क्षमता")}
          </Badge>
          <h2 className="text-2xl sm:text-4xl font-bold tracking-tight text-ink">
            {L(
              "Built for deep comprehension, not shallow answers.",
              "गहन समझ के लिए निर्मित, केवल सतही उत्तरों के लिए नहीं।",
              "सखोल आकलनासाठी डिझाइन केलेले — वरवरच्या उत्तरांसाठी नाही."
            )}
          </h2>
          <p className="mt-3 text-base text-ink-secondary leading-relaxed">
            {L(
              "Every workspace combines custom AI mentorship, verifiable source chunks, multimodal study inputs, and Sanskrit epistemology.",
              "हर वर्कस्पेस में कस्टम एआई मेंटरशिप, प्रमाणित स्रोत संदर्भ, मल्टीमॉडल अध्ययन और संस्कृत ज्ञान प्रणाली शामिल है।",
              "प्रत्येक वर्कस्पेसमध्ये कस्टम एआय मार्गदर्शन, प्रमाणित स्रोत संदर्भ आणि संस्कृत ज्ञान प्रणाली एकत्र येतात."
            )}
          </p>
        </div>

        {/* Asymmetric Bento Grid */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
          {/* Card 1 - Wide (Blue -> Cyan) */}
          <Card
            padding="lg"
            variant="interactive"
            className="md:col-span-7 flex flex-col justify-between bg-gradient-to-br from-surface via-surface to-blue-500/[0.06] dark:to-cyan-500/[0.08]"
          >
            <div>
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-cyan-500 text-white flex items-center justify-center mb-4 shadow-saas-sm">
                <BrainCircuit className="w-5 h-5" />
              </div>
              <h3 className="text-lg font-semibold text-ink">
                {L(
                  "Custom Roleplay AI Gurus",
                  "कस्टम रोलप्ले एआई गुरु",
                  "कस्टम रोलप्ले एआय गुरु"
                )}
              </h3>
              <p className="mt-2 text-sm text-ink-secondary leading-relaxed max-w-xl">
                {L(
                  "Define any expert persona—a Calculus professor, Systems Architect, Vedānta scholar, or Interview Coach. Each Guru maintains focused sessions and remembers your study context.",
                  "किसी भी विषय के विशेषज्ञ का निर्माण करें—गणित प्रोफेसर, सिस्टम आर्किटेक्ट, वेदांत विद्वान या इंटरव्यू कोच।",
                  "कोणत्याही विषयाचा तज्ज्ञ गुरु तयार करा—गणित प्राध्यापक, सिस्टम आर्किटेक्ट किंवा तत्त्वज्ञान मार्गदर्शक."
                )}
              </p>
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              {["Focused Subject Prompt", "Multi-Session History", "One-Click Presets"].map(
                (tag) => (
                  <span
                    key={tag}
                    className="px-2.5 py-1 text-xs font-medium rounded-lg bg-surface border border-line-subtle text-ink-secondary"
                  >
                    {tag}
                  </span>
                )
              )}
            </div>
          </Card>

          {/* Card 2 (Teal -> Sky) */}
          <Card
            padding="lg"
            variant="interactive"
            className="md:col-span-5 flex flex-col justify-between"
          >
            <div>
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-sky-500 text-white flex items-center justify-center mb-4 shadow-saas-sm">
                <BookOpenCheck className="w-5 h-5" />
              </div>
              <h3 className="text-lg font-semibold text-ink">
                {L(
                  "Evidence-Grounded RAG Citations",
                  "प्रमाण-आधारित RAG संदर्भ",
                  "पुरावा-आधारित RAG संदर्भ"
                )}
              </h3>
              <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
                {L(
                  "Inspect retrieved document chunks, similarity scores, and source lineage directly beside each Guru explanation so you always verify what the model reads.",
                  "प्रत्येक उत्तर के साथ प्राप्त दस्तावेज़ अंश और स्रोत जानकारी देखें।",
                  "प्रत्येक उत्तरासोबत संदर्भित दस्तऐवज अंश आणि स्रोत तपासणी पहा."
                )}
              </p>
            </div>
            <div className="mt-6 text-xs font-mono text-ink-muted border-t border-line-subtle pt-3">
              chunk_score · source_lineage · source_drawer
            </div>
          </Card>

          {/* Card 3 (Violet -> Blue) */}
          <Card padding="lg" variant="interactive" className="md:col-span-4">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-blue-500 text-white flex items-center justify-center mb-4 shadow-saas-sm">
              <FileSearch className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold text-ink">
              {L(
                "PDF, DOCX & Image OCR Studio",
                "PDF, DOCX और इमेज OCR",
                "PDF, DOCX आणि इमेज OCR"
              )}
            </h3>
            <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
              {L(
                "Upload textbooks, lecture notes, PDFs, or whiteboard photos right inside chat. UniGuru extracts text automatically for grounded Q&A.",
                "चैट में सीधे PDF, दस्तावेज़ या नोट्स की तस्वीरें अपलोड करें और तुरंत सवाल पूछें।",
                "चॅटमध्ये थेट PDF, दस्तऐवज किंवा नोट्सचे फोटो अपलोड करून प्रश्न विचारा."
              )}
            </p>
          </Card>

          {/* Card 4 (Magenta -> Coral) */}
          <Card padding="lg" variant="interactive" className="md:col-span-4">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-fuchsia-600 to-orange-500 text-white flex items-center justify-center mb-4 shadow-saas-sm">
              <Mic2 className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold text-ink">
              {L(
                "Voice & Vaani Audio Tutoring",
                "वॉइस और वाणी ऑडियो ट्यूटोरिंग",
                "आवाज आणि वाणी ऑडियो मार्गदर्शन"
              )}
            </h3>
            <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
              {L(
                "Speak naturally using Web Speech input and listen to responses with built-in audio controls and Vaani audio playback.",
                "बोलकर प्रश्न पूछें और बिल्ट-इन ऑडियो तथा वाणी प्लेबैक के साथ उत्तर सुनें।",
                "बोलून प्रश्न विचारा आणि अंगभूत ऑडियो व वाणी प्लेबॅकद्वारे उत्तरे ऐका."
              )}
            </p>
          </Card>

          {/* Card 5 (Cyan -> Blue) */}
          <Card padding="lg" variant="interactive" className="md:col-span-4">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 text-white flex items-center justify-center mb-4 shadow-saas-sm">
              <Languages className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold text-ink flex items-center gap-2">
              {L(
                "Multilingual + Sanskrit",
                "बहुभाषी + संस्कृत",
                "बहुभाषिक + संस्कृत"
              )}
              <Sparkles className="w-3.5 h-3.5 text-accent-cyan" />
            </h3>
            <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
              {L(
                "Switch seamlessly across English, Hindi (हिंदी), and Marathi (मराठी) UI, or launch the dedicated Pāṇinian Sanskrit Decoder.",
                "English, हिंदी और मराठी में सहजता से स्विच करें या संस्कृत डिकोडर उपयोग करें।",
                "English, हिंदी आणि मराठी मध्ये सहज स्विच करा किंवा संस्कृत डिकोडर वापरा."
              )}
            </p>
          </Card>
        </div>
      </div>
    </section>
  );
};
