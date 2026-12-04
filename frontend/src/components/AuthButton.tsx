import React from 'react';

interface AuthButtonProps {
  type?: 'button' | 'submit' | 'reset';
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  loading?: boolean;
  variant?: 'primary' | 'social';
  className?: string;
}

const AuthButton: React.FC<AuthButtonProps> = ({
  type = 'button',
  children,
  onClick,
  disabled = false,
  loading = false,
  variant = 'primary',
  className = ''
}) => {
  const variantClasses = {
    primary: 'ui-button--primary mt-4 w-full',
    social: 'ui-button--outline max-w-full',
  };

  const isDisabled = disabled || loading;

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={`auth-button ui-button min-h-12 ${variantClasses[variant]} ${className}`}
    >
      {loading && <span className="auth-spinner" aria-hidden="true" />}
      {children}
    </button>
  );
};

export default AuthButton;
