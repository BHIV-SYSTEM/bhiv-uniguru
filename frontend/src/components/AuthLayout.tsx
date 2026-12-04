import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import BHI from "../assets/blackhole-logo.png";
import uniLogo from "../assets/uni-logo.png";
import Navbar from "./Navbar";
import StarsCanvas from "./StarBackground";
import "./AuthExperience.css";

interface AuthLayoutProps {
  children: ReactNode;
  links?: ReactNode;
  showNavbar?: boolean;
  showPartner?: boolean;
}

export default function AuthLayout({
  children,
  links,
  showNavbar = false,
  showPartner = true,
}: AuthLayoutProps) {
  return (
    <div className="auth-experience">
      <div className="fixed inset-0 z-0">
        <StarsCanvas />
      </div>

      {showNavbar ? (
        <Navbar onLogout={() => {}} isChatStarted={false} />
      ) : (
        <header className="auth-recovery-bar ui-nav" lang="en">
          <Link to="/" className="auth-brand ui-nav-brand">
            <img src={uniLogo} alt="" width="40" height="40" />
            UniGuru
          </Link>
        </header>
      )}

      <main lang="en" className="auth-main">
        <div className="auth-layout">
          <div className="ui-card auth-form-column">
            {children}
            {links && <footer className="auth-form-links">{links}</footer>}
          </div>

          <section className="auth-story" aria-labelledby="auth-story-heading">
            <div className="auth-story-copy">
              <p className="auth-story-label">UniGuru</p>
              <h2 id="auth-story-heading">Make learning <span>your own.</span></h2>
              <p>Create an AI Guru for the subject you want to explore, then learn through conversation.</p>
            </div>

            <div className="auth-orbit" aria-hidden="true">
              <span className="auth-orbit-ring auth-orbit-ring--outer" />
              <span className="auth-orbit-ring auth-orbit-ring--middle" />
              <span className="auth-orbit-ring auth-orbit-ring--inner" />
              <span className="auth-orbit-core">
                <img src={uniLogo} alt="" width="128" height="128" />
              </span>
            </div>
          </section>
        </div>

        {showPartner && (
          <footer className="auth-partner">
            <a href="https://blackholeinfiverse.com/" target="_blank" rel="noopener noreferrer">
              <img src={BHI} alt="Blackhole Infiverse" width="40" height="40" />
            </a>
          </footer>
        )}
      </main>
    </div>
  );
}
