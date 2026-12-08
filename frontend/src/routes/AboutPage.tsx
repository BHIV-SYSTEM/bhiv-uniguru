import React from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  ArrowRight,
  BookOpen,
  Compass,
  Globe2,
  Layers,
  Sparkles,
  Volume2,
} from "lucide-react";
import {
  LotusGeometryPattern,
  UniGuruLogoLockup,
} from "../components/brand/UniGuruBrandMark";
import { Badge, Button } from "../components/ui";
import { useAuth } from "../context/AuthContext";

const AboutPage: React.FC = () => {
  const navigate = useNavigate();
  const { isLoggedIn } = useAuth();
  const { i18n } = useTranslation();

  const lang = i18n.language || "en";
  const L = (en: string, hi: string, mr: string) =>
    lang === "hi" ? hi : lang === "mr" ? mr : en;

  const features = [
    {
      icon: <Sparkles className="w-5 h-5" />,
      gradient: "from-blue-600 to-cyan-500",
      title: L("AI-Powered Gurus", "AI-संचालित गुरु", "AI-चालित गुरू"),
      description: L(
        "Converse with specialized and custom AI mentors trained around structured concepts, clarity, and step-by-step understanding.",
        "स्पष्ट अवधारणाओं और चरणबद्ध समझ के लिए विशेष और कस्टम AI गुरुओं के साथ संवाद करें।",
        "स्पष्ट संकल्पना आणि टप्प्याटप्प्याने समजून घेण्यासाठी विशेष आणि कस्टम AI गुरूंसोबत संवाद साधा."
      ),
    },
    {
      icon: <Globe2 className="w-5 h-5" />,
      gradient: "from-teal-500 to-sky-500",
      title: L("Multilingual Learning", "बहुभाषी शिक्षा", "बहुभाषिक शिक्षण"),
      description: L(
        "Switch smoothly across English, Hindi, and Marathi interfaces and interact naturally with multilingual prompts and responses.",
        "अंग्रेजी, हिंदी और मराठी इंटरफेस के बीच सहजता से बदलें और बहुभाषी रूप में सीखें।",
        "इंग्रजी, हिंदी आणि मराठी इंटरफेसमध्ये सहज स्विच करा आणि बहुभाषिक स्वरूपात शिका."
      ),
    },
    {
      icon: <BookOpen className="w-5 h-5" />,
      gradient: "from-violet-600 to-blue-500",
      title: L(
        "Sanskrit Knowledge Decoder",
        "संस्कृत ज्ञान डिकोडर",
        "संस्कृत ज्ञान डिकोडर"
      ),
      description: L(
        "Inspect Sanskrit root terms, civilizational layers, knowledge graphs, and source provenance through a dedicated decoding engine.",
        "संस्कृत मूल शब्दों, ज्ञान परतों, नॉलेज ग्राफ और स्रोत प्रमाणों का एक समर्पित इंजन में विश्लेषण करें।",
        "संस्कृत मूळ शब्द, ज्ञान स्तर, नॉलेज ग्राफ आणि स्रोत पुराव्यांचे समर्पित इंजिनद्वारे विश्लेषण करा."
      ),
    },
    {
      icon: <Volume2 className="w-5 h-5" />,
      gradient: "from-fuchsia-600 to-orange-500",
      title: L(
        "Documents & Voice Support",
        "दस्तावेज़ और वॉइस सहायता",
        "दस्तऐवज आणि व्हॉइस सहाय्य"
      ),
      description: L(
        "Upload PDFs or study images, ask questions via voice input, and listen to spoken explanations with integrated audio controls.",
        "PDF या अध्ययन छवियां अपलोड करें, आवाज़ से प्रश्न पूछें और ऑडियो के माध्यम से उत्तर सुनें।",
        "PDF किंवा अभ्यास प्रतिमा अपलोड करा, आवाजाद्वारे प्रश्न विचारा आणि ऑडिओद्वारे उत्तरे ऐका."
      ),
    },
  ];

  const techStack = [
    "React + TypeScript",
    "Aurora Design System",
    "Streaming AI Chat",
    "Sanskrit Knowledge Graph",
    "Document & OCR Context",
    "Multilingual EN · HI · MR",
  ];

  return (
    <main className="relative z-10 max-w-5xl mx-auto px-4 sm:px-6 pt-24 pb-24 sm:pb-16 space-y-8">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-2xl border border-line-subtle glass-surface p-6 sm:p-10 shadow-saas-md">
        <div className="pointer-events-none absolute -right-12 -top-12 opacity-25">
          <LotusGeometryPattern className="w-64 h-64 text-accent-cyan" />
        </div>

        <div className="relative space-y-5 max-w-3xl">
          <UniGuruLogoLockup size="sm" />
          <div>
            <Badge variant="cyan" size="sm" className="gap-1.5">
              <Compass className="w-3.5 h-3.5" />
              <span>
                {L(
                  "Ancient Indian Wisdom × Modern AI",
                  "प्राचीन भारतीय ज्ञान × आधुनिक AI",
                  "प्राचीन भारतीय ज्ञान × आधुनिक AI"
                )}
              </span>
            </Badge>
          </div>

          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-ink">
            <span className="aurora-text">
              {L(
                "About the UniGuru Learning Universe",
                "यूनिगुरु लर्निंग यूनिवर्स के बारे में",
                "युनिगुरू लर्निंग युनिव्हर्सबद्दल"
              )}
            </span>
          </h1>

          <p className="text-base text-ink-secondary leading-relaxed">
            {L(
              "UniGuru brings together disciplined classical scholarship and contemporary AI reasoning so learners can explore concepts deeply, verify sources, decode Sanskrit terms, and personalize mentors for every subject.",
              "यूनिगुरु शास्त्रीय ज्ञान परंपरा और आधुनिक AI तर्क को एक साथ लाता है ताकि विद्यार्थी विषयों को गहराई से समझ सकें, स्रोतों की जांच कर सकें और हर विषय के लिए अपना गुरु चुन सकें।",
              "युनिगुरू अभिजात भारतीय ज्ञान परंपरा आणि आधुनिक AI तर्क यांना एकत्र आणतो, जेणेकरून विद्यार्थी संकल्पना सखोलपणे समजून घेऊ शकतील, स्रोत तपासू शकतील आणि प्रत्येक विषयासाठी स्वतःचा गुरू निवडू शकतील."
            )}
          </p>
        </div>
      </section>

      {/* Mission */}
      <section className="rounded-2xl border border-line-subtle glass-surface p-6 sm:p-8 shadow-saas-sm">
        <h2 className="text-lg font-semibold text-ink mb-2">
          {L("Our Mission", "हमारा मिशन", "आमचे ध्येय")}
        </h2>
        <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
          {L(
            "To make guided, thoughtful, and culturally rooted learning accessible to every student and curious mind—turning fragmented answers into structured discovery.",
            "हर विद्यार्थी और जिज्ञासु तक मार्गदर्शित, सार्थक और सांस्कृतिक रूप से समृद्ध शिक्षा पहुंचाना, ताकि बिखरे हुए उत्तर व्यवस्थित ज्ञान में बदल सकें।",
            "प्रत्येक विद्यार्थी आणि जिज्ञासूपर्यंत मार्गदर्शित, विचारशील आणि सांस्कृतिक मुळांशी जोडलेले शिक्षण पोहोचवणे."
          )}
        </p>
      </section>

      {/* Key Features */}
      <section className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">
          {L("Core Capabilities", "मुख्य विशेषताएं", "मुख्य वैशिष्ट्ये")}
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {features.map((feature) => (
            <div
              key={feature.title}
              className="rounded-2xl border border-line-subtle glass-surface p-5 hover:border-accent/40 hover:-translate-y-0.5 transition-all shadow-saas-sm"
            >
              <div
                className={`mb-3 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br ${feature.gradient} text-white shadow-saas-sm`}
              >
                {feature.icon}
              </div>
              <h3 className="text-base font-semibold text-ink mb-1.5">
                {feature.title}
              </h3>
              <p className="text-sm text-ink-secondary leading-relaxed">
                {feature.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Architecture & Stack */}
      <section className="rounded-2xl border border-line-subtle glass-surface p-6 sm:p-8 shadow-saas-sm">
        <div className="flex items-center gap-2 mb-4">
          <Layers className="w-4 h-4 text-accent-cyan" />
          <h2 className="text-lg font-semibold text-ink">
            {L("Platform Foundations", "तकनीकी आधार", "प्लॅटफॉर्म तंत्रज्ञान")}
          </h2>
        </div>
        <div className="flex flex-wrap gap-2">
          {techStack.map((item) => (
            <span
              key={item}
              className="rounded-full border border-line-subtle bg-surface-subtle px-3 py-1.5 text-xs font-medium text-ink-secondary"
            >
              {item}
            </span>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="rounded-2xl border border-blue-500/25 bg-gradient-to-r from-blue-600/12 via-cyan-500/10 to-violet-600/12 p-6 sm:p-8 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-5">
        <div>
          <h2 className="text-xl font-bold text-ink">
            {L("Get Started Today", "आज ही शुरुआत करें", "आजच सुरुवात करा")}
          </h2>
          <p className="mt-1 text-sm text-ink-secondary">
            {L(
              "Enter the UniGuru workspace or create your learning profile in seconds.",
              "यूनिगुरु कार्यक्षेत्र में प्रवेश करें या कुछ ही क्षणों में अपना खाता बनाएं।",
              "युनिगुरू कार्यक्षेत्रात प्रवेश करा किंवा काही सेकंदात तुमचे खाते तयार करा."
            )}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button
            variant="outline"
            size="md"
            onClick={() => navigate("/signup")}
          >
            {L("Create Account", "खाता बनाएं", "खाते तयार करा")}
          </Button>
          <Button
            variant="primary"
            size="md"
            rightIcon={<ArrowRight className="w-4 h-4" />}
            onClick={() => navigate(isLoggedIn ? "/chatpage" : "/login")}
          >
            {isLoggedIn
              ? L("Open Workspace", "चैट खोलें", "चॅट उघडा")
              : L("Sign In", "लॉगिन करें", "लॉगिन करा")}
          </Button>
        </div>
      </section>
    </main>
  );
};

export default AboutPage;
