import React from "react";

interface AuthCardProps {
  children: React.ReactNode;
  title: string;
  subtitle?: string;
  className?: string;
}

const AuthCard: React.FC<AuthCardProps> = ({
  children,
  title,
  subtitle,
  className = "",
}) => {
  return (
    <div
      className={`
        w-full rounded-2xl
        glass-surface
        border border-line-subtle
        shadow-saas-lg
        text-ink
        p-6 sm:p-8
        transition-colors duration-200
        ${className}
      `}
    >
      <div className="mb-6">
        <h2 className="text-2xl sm:text-[26px] font-bold tracking-tight text-ink">
          {title}
        </h2>
        {subtitle && (
          <p className="text-sm text-ink-secondary mt-1.5 leading-relaxed">
            {subtitle}
          </p>
        )}
      </div>

      <div>{children}</div>
    </div>
  );
};

export default AuthCard;
