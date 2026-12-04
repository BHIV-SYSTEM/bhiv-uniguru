import type { ReactNode } from "react";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import type { IconDefinition } from "@fortawesome/free-solid-svg-icons";

interface AuthCardProps {
  children: ReactNode;
  title: string;
  subtitle?: string;
  icon: IconDefinition;
  tone?: "neutral" | "success" | "warning";
}

export default function AuthCard({ children, title, subtitle, icon, tone = "neutral" }: AuthCardProps) {
  return (
    <div className="ui-auth-card auth-card">
      <header className="auth-card-heading">
        <span className="auth-card-icon" data-tone={tone} aria-hidden="true">
          <FontAwesomeIcon icon={icon} />
        </span>
        <h1 className="ui-title">{title}</h1>
        {subtitle && <p className="ui-muted">{subtitle}</p>}
      </header>
      {children}
    </div>
  );
}
