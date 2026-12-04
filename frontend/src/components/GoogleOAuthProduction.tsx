
import React, { useEffect, useRef } from 'react';
import toast from 'react-hot-toast';

interface GoogleOAuthProductionProps {
  onSuccess: (credential: string) => void;
  onError?: (error: any) => void;
  text?: string;
  disabled?: boolean;
  className?: string;
}

declare global {
  interface Window {
    google: any;
    googleSignInCallback: (response: any) => void;
    __googleGsiInitialized?: boolean;
  }
}

const GoogleOAuthProduction: React.FC<GoogleOAuthProductionProps> = ({
  onSuccess,
  onError,
  text = 'Continue with Google',
  disabled = false,
  className = '',
}) => {
  const buttonRef = useRef<HTMLDivElement>(null);
  const callbacksRef = useRef({ onSuccess, onError });
  const mountedRef = useRef(false);

  // Always use the latest React callbacks.
  useEffect(() => {
    callbacksRef.current = { onSuccess, onError };
  }, [onSuccess, onError]);

  useEffect(() => {
    mountedRef.current = true;

    const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;

    if (!clientId || clientId === 'your-google-client-id-here') {
      console.error('Google Client ID is not configured.');
      toast.error('Google authentication is not configured.');
      return;
    }

    let cancelled = false;

    const handleCredentialResponse = (response: any) => {
      if (!mountedRef.current) return;

      if (response?.credential) {
        callbacksRef.current.onSuccess(response.credential);
      } else {
        const error = new Error(
          'No credential received from Google.'
        );

        callbacksRef.current.onError?.(error);
        toast.error('Google authentication failed.');
      }
    };

    // Google calls this callback after successful sign-in.
    window.googleSignInCallback = handleCredentialResponse;

    const renderGoogleButton = () => {
      if (
        cancelled ||
        !mountedRef.current ||
        !buttonRef.current ||
        !window.google?.accounts?.id
      ) {
        return;
      }

      try {
        // Initialize Google Identity Services only once.
        if (!window.__googleGsiInitialized) {
          window.google.accounts.id.initialize({
            client_id: clientId,

            callback: (response: any) => {
              // Resolve the latest registered callback.
              window.googleSignInCallback?.(response);
            },

            auto_select: false,
            cancel_on_tap_outside: true,

            // We use the actual Google button, not One Tap.
            use_fedcm_for_prompt: false,
          });

          window.__googleGsiInitialized = true;
        }

        // Clear any previously rendered button.
        buttonRef.current.innerHTML = '';

        // Render Google's official Sign-In button.
        window.google.accounts.id.renderButton(
          buttonRef.current,
          {
            type: 'standard',
            theme: 'outline',
            size: 'large',
            text: text.toLowerCase().includes('sign in')
              ? 'signin_with'
              : 'continue_with',
            shape: 'rectangular',
            logo_alignment: 'left',
            width: Math.min(
              buttonRef.current.clientWidth || 350,
              400
            ),
          }
        );

      } catch (error) {
        console.error(
          'Google Sign-In initialization error:',
          error
        );

        callbacksRef.current.onError?.(error);
        toast.error('Unable to initialize Google Sign-In.');
      }
    };

    const loadGoogleScript = () => {
      if (window.google?.accounts?.id) {
        renderGoogleButton();
        return;
      }

      let script = document.querySelector<HTMLScriptElement>(
        'script[src="https://accounts.google.com/gsi/client"]'
      );

      if (!script) {
        script = document.createElement('script');
        script.src = 'https://accounts.google.com/gsi/client';
        script.async = true;
        script.defer = true;
        document.head.appendChild(script);
      }

      const handleLoad = () => {
        if (!cancelled) {
          renderGoogleButton();
        }
      };

      const handleError = () => {
        if (!cancelled) {
          console.error(
            'Failed to load Google Identity Services.'
          );

          const error = new Error(
            'Failed to load Google authentication.'
          );

          callbacksRef.current.onError?.(error);
          toast.error('Google Sign-In is unavailable. Please retry.');
        }
      };

      script.addEventListener('load', handleLoad);
      script.addEventListener('error', handleError);

      // Handle a script that finished loading before listeners
      // were attached.
      if (window.google?.accounts?.id) {
        renderGoogleButton();
      }

      return () => {
        script?.removeEventListener('load', handleLoad);
        script?.removeEventListener('error', handleError);
      };
    };

    const removeListeners = loadGoogleScript();

    return () => {
      cancelled = true;
      mountedRef.current = false;
      removeListeners?.();
    };
  }, [text]);

  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;

  const isConfigured =
    clientId &&
    clientId !== 'your-google-client-id-here';

  if (!isConfigured) {
    return (
      <button
        type="button"
        disabled
        className={`ui-button ui-button--outline min-h-12 w-full opacity-60 cursor-not-allowed ${className}`}
        title="Configure VITE_GOOGLE_CLIENT_ID"
      >
        <svg className="w-5 h-5 shrink-0" viewBox="0 0 24 24">
          <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
          <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
          <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
          <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
        </svg>
        <span className="text-xs sm:text-sm font-medium">{text} (Setup Required)</span>
      </button>
    );
  }

  return (
    <div
      className={`w-full flex justify-center ${className}`}
      style={{
        opacity: disabled ? 0.5 : 1,
        pointerEvents: disabled ? 'none' : 'auto',
      }}
    >
      <div
        ref={buttonRef}
        className="w-full flex justify-center"
        style={{
          minHeight: '44px',
          width: '100%',
        }}
      />
    </div>
  );
};

export default GoogleOAuthProduction;
