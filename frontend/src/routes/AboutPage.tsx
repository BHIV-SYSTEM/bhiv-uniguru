import { Link, useNavigate } from "react-router-dom";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  faArrowRight,
  faBookOpen,
  faChevronLeft,
  faComments,
  faGraduationCap,
  faLayerGroup,
} from "@fortawesome/free-solid-svg-icons";
import { useAuth } from "../context/AuthContext";
import uniguru from "../assets/uni-logo.png";
import { useTranslation } from "react-i18next";
import "./PublicPages.css";

const languages = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "mr", label: "मराठी" },
] as const;

const values = [
  { key: "personal", icon: faGraduationCap },
  { key: "breadth", icon: faBookOpen },
  { key: "conversation", icon: faComments },
  { key: "continuity", icon: faLayerGroup },
] as const;

const technologies = ["machineLearning", "languageProcessing", "adaptiveLearning", "analysis"] as const;

export default function AboutPage() {
  const navigate = useNavigate();
  const { isLoggedIn } = useAuth();
  const { t, i18n } = useTranslation();

  return (
    <div className="public-page public-about">
      <main className="public-container">
        <div className="public-about-toolbar">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="ui-button ui-button--outline ui-button--icon"
            aria-label={t("aboutPage.back")}
          >
            <FontAwesomeIcon icon={faChevronLeft} aria-hidden="true" />
          </button>
          <div className="public-language" role="group" aria-label={t("language")}>
            {languages.map(({ code, label }) => (
              <button
                key={code}
                type="button"
                lang={code}
                onClick={() => void i18n.changeLanguage(code)}
                aria-pressed={i18n.resolvedLanguage === code}
                className="ui-button"
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <header className="public-hero public-hero--editorial public-enter">
          <div className="public-hero-copy">
            <div className="public-about-brand">
              <img src={uniguru} alt="" width="46" height="46" />
              <p className="public-kicker">{t("aboutPage.title")}</p>
            </div>
            <h1 className="public-display">
              {t("aboutPage.headline")}
              <span>{t("aboutPage.headlineAccent")}</span>
            </h1>
            <p className="public-lead">{t("aboutPage.intro")}</p>
          </div>
          <section className="ui-card public-mission" aria-labelledby="about-mission-title">
            <span className="public-icon" aria-hidden="true"><FontAwesomeIcon icon={faGraduationCap} /></span>
            <h2 id="about-mission-title">{t("aboutPage.mission.title")}</h2>
            <p>{t("aboutPage.mission.description")}</p>
          </section>
        </header>

        <section className="public-section public-editorial-grid" aria-labelledby="about-values-title">
          <div className="public-section-heading">
            <h2 id="about-values-title">{t("aboutPage.values.title")}</h2>
            <p>{t("aboutPage.values.intro")}</p>
          </div>
          <div className="public-values">
            {values.map(({ key, icon }) => (
              <article className="public-value" key={key}>
                <span className="public-icon" aria-hidden="true"><FontAwesomeIcon icon={icon} /></span>
                <div>
                  <h3>{t(`aboutPage.values.${key}.title`)}</h3>
                  <p>{t(`aboutPage.values.${key}.description`)}</p>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="public-section public-editorial-grid" aria-labelledby="about-tech-title">
          <div className="public-section-heading">
            <h2 id="about-tech-title">{t("aboutPage.technology.title")}</h2>
            <p>{t("aboutPage.technology.description")}</p>
          </div>
          <ul className="public-technology">
            {technologies.map((technology) => (
              <li key={technology}>
                <FontAwesomeIcon icon={faLayerGroup} aria-hidden="true" />
                {t(`aboutPage.technology.${technology}`)}
              </li>
            ))}
          </ul>
        </section>

        <section className="public-section public-callout" aria-labelledby="about-cta-title">
          <div>
            <h2 id="about-cta-title">{t("aboutPage.cta.title")}</h2>
            <p>{t("aboutPage.cta.description")}</p>
          </div>
          <div className="public-actions">
            <Link to="/signup" className="ui-button ui-button--primary public-action">
              {t("signup")}
              <FontAwesomeIcon icon={faArrowRight} aria-hidden="true" />
            </Link>
            <Link to={isLoggedIn ? "/chatpage" : "/login"} className="ui-button ui-button--outline public-action">
              {isLoggedIn ? t("aboutPage.openChat") : t("login")}
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
