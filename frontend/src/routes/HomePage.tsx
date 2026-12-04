import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  faArrowDown,
  faArrowRight,
  faBookOpen,
  faBrain,
  faComments,
  faCompass,
  faFlask,
  faGraduationCap,
  faSquareRootVariable,
  faUserPlus,
} from "@fortawesome/free-solid-svg-icons";
import BHI from "../assets/blackhole-logo.png";
import uniLogo from "../assets/uni-logo.png";
import { useAuth } from "../context/AuthContext";
import "./PublicPages.css";

const mentorTypes = ["mathProfessor", "scientist", "philosopher", "historian", "codeMentor", "languageTutor"] as const;
const features = [
  { key: "create", icon: faUserPlus },
  { key: "roleplay", icon: faBrain },
  { key: "learn", icon: faBookOpen },
] as const;
const steps = [
  { key: "choose", icon: faGraduationCap },
  { key: "chat", icon: faComments },
  { key: "tools", icon: faCompass },
] as const;

interface HomePageProps {
  onChatStarted: () => void;
}

function ProductPreview() {
  const { t } = useTranslation();

  return (
    <figure className="public-preview">
      <figcaption className="public-preview-caption">
        <FontAwesomeIcon icon={faCompass} aria-hidden="true" />
        {t("landing.preview.caption")}
      </figcaption>
      <div className="public-preview-shell">
        <div className="public-preview-header">
          <img src={uniLogo} alt="" width="36" height="36" />
          <span>{t("landing.preview.workspace")}</span>
        </div>
        <div className="public-preview-grid">
          <div className="public-preview-mentors">
            <p>{t("landing.preview.examples")}</p>
            <ul>
              <li><FontAwesomeIcon icon={faSquareRootVariable} aria-hidden="true" />{t("home.mathProfessor")}</li>
              <li><FontAwesomeIcon icon={faFlask} aria-hidden="true" />{t("home.scientist")}</li>
            </ul>
          </div>
          <div className="public-preview-chat">
            <div className="public-orbit" aria-hidden="true">
              <span className="public-orbit-outer" />
              <span className="public-orbit-inner" />
              <span className="public-orbit-core"><FontAwesomeIcon icon={faGraduationCap} /></span>
            </div>
            <div className="public-preview-chat-copy">
              <p>{t("landing.preview.chat")}</p>
              <span>{t("landing.preview.chatCopy")}</span>
            </div>
          </div>
        </div>
        <div className="public-preview-footer">
          <FontAwesomeIcon icon={faCompass} aria-hidden="true" />
          <span>{t("landing.preview.tools")}</span>
        </div>
      </div>
    </figure>
  );
}

export default function HomePage({ onChatStarted }: HomePageProps) {
  const [isLetChatVisible, setIsLetChatVisible] = useState(true);
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { isLoggedIn, isAuthLoading } = useAuth();

  const handleLetChatClick = () => {
    if (isAuthLoading || !isLoggedIn) {
      navigate("/login");
      return;
    }
    setIsLetChatVisible(false);
    onChatStarted();
    navigate("/chatpage");
  };

  const createGuruButton = () => (
    <button type="button" className="ui-button ui-button--primary public-action" onClick={handleLetChatClick}>
      {t("landing.createAction")}
      <FontAwesomeIcon icon={faArrowRight} aria-hidden="true" />
    </button>
  );

  return (
    <div className="public-page public-home">
      <main className="public-container">
        <header className="public-hero public-enter">
          <div className="public-hero-copy">
            <p className="public-kicker">{t("home.taglineMobile")}</p>
            <h1 className="public-display">
              {t("landing.headline")}
              <span>{t("landing.headlineAccent")}</span>
            </h1>
            <p className="public-lead">{t("landing.description")}</p>
            <div className="public-actions">
              {isLetChatVisible && createGuruButton()}
              <a className="ui-button ui-button--outline public-action" href="#how-it-works">
                {t("landing.how.title")}
                <FontAwesomeIcon icon={faArrowDown} aria-hidden="true" />
              </a>
            </div>
          </div>
          <ProductPreview />
        </header>

        <section className="public-section" aria-labelledby="home-features-title">
          <div className="public-section-heading">
            <h2 id="home-features-title">{t("landing.features.title")}</h2>
            <p>{t("landing.features.description")}</p>
          </div>
          <div className="public-card-grid">
            {features.map(({ key, icon }) => (
              <article className="ui-card public-feature" key={key}>
                <span className="public-icon" aria-hidden="true"><FontAwesomeIcon icon={icon} /></span>
                <h3>{t(`landing.features.${key}.title`)}</h3>
                <p>{t(`landing.features.${key}.description`)}</p>
              </article>
            ))}
          </div>
          <aside className="public-mentors" aria-labelledby="mentor-types-title">
            <h3 id="mentor-types-title">{t("home.popular")}</h3>
            <ul className="public-tag-list">
              {mentorTypes.map((mentor) => <li key={mentor}>{t(`home.${mentor}`)}</li>)}
            </ul>
          </aside>
        </section>

        <section id="how-it-works" tabIndex={-1} className="public-section public-jump-target" aria-labelledby="how-title">
          <div className="public-section-heading">
            <h2 id="how-title">{t("landing.how.title")}</h2>
          </div>
          <ol className="public-steps">
            {steps.map(({ key, icon }, index) => (
              <li key={key} className="public-step">
                <div className="public-step-marker" aria-hidden="true">
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <FontAwesomeIcon icon={icon} />
                </div>
                <h3>{t(`landing.how.${key}.title`)}</h3>
                <p>{t(`landing.how.${key}.description`)}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="public-section public-callout" aria-labelledby="home-cta-title">
          <div>
            <h2 id="home-cta-title">{t("landing.cta.title")}</h2>
            <p>{t("landing.cta.description")}</p>
          </div>
          <div className="public-actions">
            {isLetChatVisible && createGuruButton()}
          </div>
        </section>
      </main>
      <footer className="public-container public-footer">
        <a href="https://blackholeinfiverse.com/" target="_blank" rel="noopener noreferrer">
          <img src={BHI} alt="Blackhole Infiverse" width="44" height="44" />
        </a>
      </footer>
    </div>
  );
}
