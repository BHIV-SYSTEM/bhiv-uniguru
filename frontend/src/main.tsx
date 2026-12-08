import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './i18n'
import App from './App.tsx'
import { BrowserRouter } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { GuruProvider } from './context/GuruContext'
import { ChatProvider } from './context/ChatContext'
import { CosmosThemeProvider } from './context/CosmosThemeContext'
import { ThemeProvider } from './context/ThemeContext'
import ErrorBoundary from './components/ErrorBoundary'

// Propagate optional WhatsApp microservice URL from environment to the MITRA companion script
if (typeof window !== 'undefined') {
  const configuredWhatsAppUrl = (import.meta.env.VITE_WHATSAPP_SERVICE_URL as string | undefined)?.trim();
  (window as unknown as Record<string, unknown>).__WHATSAPP_SERVICE_URL = configuredWhatsAppUrl || '';
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <ThemeProvider>
          <CosmosThemeProvider>
            <AuthProvider>
              <GuruProvider>
                <ChatProvider>
                  <App />
                </ChatProvider>
              </GuruProvider>
            </AuthProvider>
          </CosmosThemeProvider>
        </ThemeProvider>
      </BrowserRouter>
    </ErrorBoundary>
  </StrictMode>,
)
