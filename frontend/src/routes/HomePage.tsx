import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import i18n from "../i18n";
import { useAuth } from "../context/AuthContext";
import { HeroSection } from "../components/landing/HeroSection";
import { FeaturesBento } from "../components/landing/FeaturesBento";
import { GuruShowcaseSection } from "../components/landing/GuruShowcaseSection";
import { SanskritIntelligenceSection } from "../components/landing/SanskritIntelligenceSection";
import { ToolsAndWorkflowSection } from "../components/landing/ToolsAndWorkflowSection";
import { LandingFooter } from "../components/landing/LandingFooter";

interface HomePageProps {
  onChatStarted: () => void;
}

const HomePage: React.FC<HomePageProps> = ({ onChatStarted }) => {
  const navigate = useNavigate();
  const { isLoggedIn, isAuthLoading } = useAuth();
  const [currentLanguage, setCurrentLanguage] = useState(i18n.language);

  useEffect(() => {
    const onLanguageChanged = (lng: string) => setCurrentLanguage(lng);
    i18n.on("languageChanged", onLanguageChanged);
    return () => {
      i18n.off("languageChanged", onLanguageChanged);
    };
  }, []);

  const L = (en: string, hi: string, mr: string) =>
    currentLanguage === "hi" ? hi : currentLanguage === "mr" ? mr : en;

  const handleStartLearning = () => {
    if (isAuthLoading || !isLoggedIn) {
      navigate("/login");
      return;
    }
    onChatStarted();
    navigate("/chatpage");
  };

  const handleExploreFeatures = () => {
    const el = document.getElementById("features");
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  };

  const handleOpenDecoder = () => {
    if (!isAuthLoading && isLoggedIn) {
      navigate("/sanskrit-decoder");
      return;
    }
    navigate("/login");
  };

  return (
    <div className="relative min-h-screen bg-transparent text-ink transition-colors duration-200">
      <main>
        <HeroSection
          onStartLearning={handleStartLearning}
          onExploreFeatures={handleExploreFeatures}
          isLoggedIn={isLoggedIn}
          L={L}
        />

        <FeaturesBento L={L} />

        <GuruShowcaseSection
          onStartLearning={handleStartLearning}
          L={L}
        />

        <SanskritIntelligenceSection
          onOpenDecoder={handleOpenDecoder}
          L={L}
        />

        <ToolsAndWorkflowSection L={L} />
      </main>

      <LandingFooter
        onStartLearning={handleStartLearning}
        isLoggedIn={isLoggedIn}
        L={L}
      />
    </div>
  );
};

export default HomePage;
