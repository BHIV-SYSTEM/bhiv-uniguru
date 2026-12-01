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
import ErrorBoundary from './components/ErrorBoundary'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <CosmosThemeProvider>
          <AuthProvider>
            <GuruProvider>
              <ChatProvider>
                <App />
              </ChatProvider>
            </GuruProvider>
          </AuthProvider>
        </CosmosThemeProvider>
      </BrowserRouter>
    </ErrorBoundary>
  </StrictMode>,
)
