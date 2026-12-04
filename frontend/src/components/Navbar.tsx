import React, { useState, useEffect, useId, useRef } from "react";
import { Link, matchPath, useLocation, useNavigate } from "react-router-dom";
import uniguru from "../assets/uni-logo.png";
import userimage from "../assets/userimage.png";
import guruLogo from "../assets/guru.png";
import SafeImage from "./SafeImage";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
// import { useAuth } from "../context/AuthContext";
import {
  faTimes,
  faBars,
  faComments,
  faSignOutAlt,
  faSignInAlt,
  faInfoCircle,
  faTrash,
  faEdit,
  faUserPlus,
  faChevronLeft,
  faChevronRight,
  faTools,
} from "@fortawesome/free-solid-svg-icons";
import BubblyButton from "./BubblyButton";
import ConfirmationModal from "./ConfirmationModal";
import { useGuru } from "../context/GuruContext";
import { useChat } from "../context/ChatContext";
import { useAuth } from "../context/AuthContext";
import { createCustomGuru } from "../helpers/api-communicator";
import toast from "react-hot-toast";
import { useTranslation } from 'react-i18next';
import i18n from '../i18n';
import { ChevronDown, Moon, Sparkles } from "lucide-react";
import { useCosmosTheme } from "../context/CosmosThemeContext";

interface NavbarProps {
  onLogout: () => void;
  isChatStarted: boolean;
  onCreateNewChat?: () => void;
  isCreatingChat?: boolean;
}

const Navbar: React.FC<NavbarProps> = ({
  onLogout,
  isChatStarted,
  onCreateNewChat,
  isCreatingChat
}) => {
  const location = useLocation();
  const isChatPage = Boolean(matchPath("/chatpage", location.pathname));
  const navigate = useNavigate();
  const { user, isLoggedIn } = useAuth();
  const { t } = useTranslation();
  const { gurus, addGuru, removeGuru, selectedGuru, refreshGurus, selectGuru } = useGuru();
  const { getChatsByGuru, selectChat, currentChatId, deleteChat, renameChat } = useChat();
  const { theme, toggleTheme } = useCosmosTheme();

  // Dropdown states
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [guruMenuOpen, setGuruMenuOpen] = useState(false);

  // Mobile sidebar states (only used on mobile)
  const [activeSection, setActiveSection] = useState<'gurus' | 'chats'>('gurus');
  const [showCreateForm, setShowCreateForm] = useState(false);
    const [, ] = useState<string | null>(null);
  const [editingChat, setEditingChat] = useState<string | null>(null);
  const [editingChatName, setEditingChatName] = useState('');

  // Mobile onboarding helper
  const [showOnboardingMobile, setShowOnboardingMobile] = useState<boolean>(() => {
    try {
      const dismissed = localStorage.getItem('guruOnboardingDismissed') === 'true';
      return !dismissed;
    } catch {
      return true;
    }
  });
  const [showPresetsMobile, setShowPresetsMobile] = useState<boolean>(true);

  // Global helper UI enable/disable toggle (persisted)
  const [helperEnabled, setHelperEnabled] = useState<boolean>(() => {
    try {
      return localStorage.getItem('guruOnboardingDismissed') !== 'true';
    } catch {
      return true;
    }
  });
  const setHelper = (enable: boolean) => {
    setHelperEnabled(enable);
    setShowOnboardingMobile(enable);
    try {
      localStorage.setItem('guruOnboardingDismissed', enable ? 'false' : 'true');
    } catch {}
    try {
      // Broadcast to the rest of the app so tips update instantly without refresh
      window.dispatchEvent(new CustomEvent('helper-ui-changed', { detail: { enabled: enable } }) as any);
    } catch {}
    toast.success(`Helper UI ${enable ? 'enabled' : 'disabled'}`, { id: 'toggle-helper-ui' });
  };

  // Presets for mobile quick-start (same as desktop)
  const guruPresets: { emoji: string; name: string; subject: string; description: string; tagline?: string }[] = [
    { emoji: '📐', name: 'Math Tutor', subject: 'Mathematics (Algebra, Calculus, Geometry)', description: 'Patient tutor who explains step-by-step with examples and checks understanding.', tagline: 'Step-by-step explanations with examples' },
    { emoji: '💻', name: 'Coding Mentor', subject: 'Programming (JavaScript, Python)', description: 'Practical mentor who writes clear code, explains concepts simply, and provides best practices.', tagline: 'Clear code, simple explanations' },
    { emoji: '⚛️', name: 'Physics Coach', subject: 'Physics (Mechanics, Electricity, Waves)', description: 'Explains concepts with analogies and visual intuition; helps with problem-solving.', tagline: 'Analogies and visual intuition' },
    { emoji: '✍️', name: 'Essay Coach', subject: 'Writing & Essays', description: 'Helps outline a thesis, improve clarity, suggest revisions, and cite sources properly.', tagline: 'Structure, clarity, and feedback' },
    { emoji: '🗣️', name: 'Language Buddy', subject: 'Languages (English practice)', description: 'Conversational practice with friendly corrections and useful phrases.', tagline: 'Conversation and gentle corrections' },
    { emoji: '📊', name: 'Data Science Guru', subject: 'Data Science (Python, Pandas, ML)', description: 'Guides through EDA, data cleaning, model building, and evaluation with practical tips.', tagline: 'From data cleaning to models' },
    { emoji: '🎯', name: 'Interview Prep Coach', subject: 'Interview Prep (Behavioral & Technical)', description: 'Practices common questions, provides behavioral frameworks, and offers feedback.', tagline: 'Mock questions and feedback' },
    { emoji: '🧪', name: 'Chemistry Tutor', subject: 'Chemistry (Organic, Inorganic, Physical)', description: 'Breaks down reactions and mechanisms, builds chemical intuition with examples.', tagline: 'Reactions, mechanisms, and intuition' },
    { emoji: '🏛️', name: 'History Guide', subject: 'History (World, Modern)', description: 'Explains timelines, causes, and consequences with memorable summaries.', tagline: 'Timelines and cause/effect' },
    { emoji: '💼', name: 'Business Strategy Advisor', subject: 'Business/Strategy (Case Studies)', description: 'Uses structured thinking, hypotheses, and classic frameworks to solve cases.', tagline: 'MECE, hypotheses, and frameworks' },
  ];

  // Horizontal scrolling ref for mobile presets carousel
  const presetsScrollRefMobile = useRef<HTMLDivElement>(null);
  const scrollPresetsMobile = (dir: 'left' | 'right') => {
    const el = presetsScrollRefMobile.current;
    if (!el) return;
    const amount = Math.max(220, Math.floor(el.clientWidth * 0.85));
    el.scrollBy({ left: dir === 'left' ? -amount : amount, behavior: 'smooth' });
  };

  // Form states for guru creation
  const [guruFormData, setGuruFormData] = useState({
    name: '',
    subject: '',
    description: ''
  });

  // Confirmation modal states
  const [showConfirmModal, setShowConfirmModal] = useState(false);
  const [confirmAction, setConfirmAction] = useState<{
    type: 'deleteGuru' | 'deleteChat';
    id: string;
    name: string;
    action: () => void;
  } | null>(null);

  // Refs for dropdown management
  const userRef = useRef<HTMLDivElement>(null);
  const mobileMenuRef = useRef<HTMLDivElement>(null);
  const mobileMenuButtonRef = useRef<HTMLButtonElement>(null);
  const mobileMenuId = useId();
  const langRef = useRef<HTMLDivElement>(null);
  const guruRef = useRef<HTMLDivElement>(null);

  // Handle guru creation
  const handleCreateGuru = async () => {
    if (!user || !guruFormData.name.trim() || !guruFormData.subject.trim()) {
      toast.error("Please fill in name and subject", {
        icon: '⚠️'
      });
      return;
    }

    toast.loading("Creating guru...", { id: "create-guru" });

    try {
      const newGuruResponse = await createCustomGuru(
        user.id,
        guruFormData.name.trim(),
        guruFormData.subject.trim(),
        guruFormData.description.trim()
      );

      const newGuru = {
        id: newGuruResponse.chatbot?._id || newGuruResponse.guru?.id || newGuruResponse.id,
        name: newGuruResponse.chatbot?.name || guruFormData.name.trim(),
        subject: newGuruResponse.chatbot?.subject || guruFormData.subject.trim(),
        description: newGuruResponse.chatbot?.description || guruFormData.description.trim(),
        userid: user.id
      };

      addGuru(newGuru);
      // Immediately select the newly created guru
      selectGuru(newGuru);
      // Sync with backend to ensure consistent state
      try {
        await refreshGurus();
      } catch (err) {
        console.warn('Could not refresh gurus immediately:', err);
      }

      setGuruFormData({ name: '', subject: '', description: '' });
      setShowCreateForm(false);
      try {
        localStorage.setItem('guruOnboardingDismissed', 'true');
      } catch {}
      setShowOnboardingMobile(false);

      toast.success("Guru created successfully!", {
        id: "create-guru",
        icon: '🎉'
      });
    } catch (error) {
      console.error('Error creating guru:', error);
      toast.error("Failed to create guru. Please try again.", {
        id: "create-guru",
        icon: '❌'
      });
    }
  };

  // Toggle functions
  const toggleUserDropdown = () => setUserDropdownOpen(!userDropdownOpen);

  // Confirmation modal functions
  const showDeleteConfirmation = (type: 'deleteGuru' | 'deleteChat', id: string, name: string, action: () => void) => {
    setConfirmAction({ type, id, name, action });
    setShowConfirmModal(true);
  };

  const handleConfirmDelete = () => {
    if (confirmAction) {
      confirmAction.action();
    }
  };

  const handleCancelDelete = () => {
    setShowConfirmModal(false);
    setConfirmAction(null);
  };

  // Close dropdowns on outside click
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent | TouchEvent) => {
      const target = event.target as Node;

      // Close user dropdown if clicking outside
      if (userDropdownOpen && userRef.current && !userRef.current.contains(target)) {
        setUserDropdownOpen(false);
      }

      // Close mobile menu if clicking outside the menu area AND not on the toggle button
      if (mobileMenuOpen && !showConfirmModal && mobileMenuRef.current && !mobileMenuRef.current.contains(target)) {
        // Check if the click is on the mobile menu button or its children
        if (mobileMenuButtonRef.current && !mobileMenuButtonRef.current.contains(target)) {
          setMobileMenuOpen(false);
        }
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("touchstart", handleClickOutside);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("touchstart", handleClickOutside);
    };
  }, [userDropdownOpen, mobileMenuOpen, showConfirmModal]);

  useEffect(() => {
    if (!mobileMenuOpen || showConfirmModal) return;

    const handleEscape = (event: KeyboardEvent) => {
      const trigger = mobileMenuButtonRef.current;
      if (event.key !== "Escape" || event.defaultPrevented || !trigger?.getClientRects().length) return;

      event.preventDefault();
      setMobileMenuOpen(false);
      trigger.focus();
    };

    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [mobileMenuOpen, showConfirmModal]);

  // Close language and guru dropdowns on outside click or Escape
  useEffect(() => {
    const handler = (event: MouseEvent | TouchEvent) => {
      const target = event.target as Node;
      if (langMenuOpen && langRef.current && !langRef.current.contains(target)) {
        setLangMenuOpen(false);
      }
      if (guruMenuOpen && guruRef.current && !guruRef.current.contains(target)) {
        setGuruMenuOpen(false);
      }
    };
    const keyHandler = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        if (guruMenuOpen) setGuruMenuOpen(false);
        if (langMenuOpen) setLangMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    document.addEventListener('touchstart', handler);
    document.addEventListener('keydown', keyHandler);
    return () => {
      document.removeEventListener('mousedown', handler);
      document.removeEventListener('touchstart', handler);
      document.removeEventListener('keydown', keyHandler);
    };
  }, [langMenuOpen, guruMenuOpen]);

  // Listen for Create Guru trigger from chat area (mobile)
  useEffect(() => {
    const onOpenGuruCreate = (_e: Event) => {
      if (isChatPage && mobileMenuButtonRef.current?.getClientRects().length) {
        setMobileMenuOpen(true);
        setActiveSection('gurus');
        setShowCreateForm(true);
      }
    };
    const onOpenGuruSelect = () => {
      const trigger = mobileMenuButtonRef.current;
      if (!isChatPage || !trigger?.getClientRects().length) return;
      setActiveSection('gurus');
      setMobileMenuOpen(true);
      trigger.focus();
    };
    window.addEventListener('open-guru-select', onOpenGuruSelect);
    window.addEventListener('open-guru-create' as any, onOpenGuruCreate as EventListener);
    return () => {
      window.removeEventListener('open-guru-create' as any, onOpenGuruCreate as EventListener);
      window.removeEventListener('open-guru-select', onOpenGuruSelect);
    };
  }, [isChatPage]);

  const isHomePage = location.pathname === "/";
  const isAboutPage = Boolean(matchPath("/about", location.pathname));
  const isPublicPage = isHomePage || isAboutPage || ["/login", "/signup"].includes(location.pathname);
  const compactNavClass = isChatPage ? "lg:hidden" : "md:hidden";
  const currentLanguage = i18n.resolvedLanguage || i18n.language;
  const visibleChats = isChatPage && mobileMenuOpen && activeSection === 'chats' && selectedGuru
    ? getChatsByGuru(selectedGuru.id) : [];

  
  return (
    <>
      {/* Main Navbar */}
      <nav className="ui-nav fixed inset-x-0 top-0 z-50" data-workspace-nav={isChatPage || undefined}>
        <div className="w-full px-4 sm:px-6">
          <div className="flex items-center justify-between h-16">

            {/* Logo Section - Extreme Left */}
            <Link
              to="/"
              aria-current={isHomePage ? "page" : undefined}
              className="group flex min-w-0 items-center space-x-3 rounded-lg"
            >
              <img
                src={uniguru}
                alt=""
                className="h-10 w-10 shrink-0 object-contain motion-safe:transition-transform motion-safe:group-hover:scale-105 sm:h-12 sm:w-12"
              />
              <span className="ui-nav-brand text-xl font-bold sm:text-2xl">
                UniGuru
              </span>
            </Link>

            {/* Desktop Auth Section - Extreme Right */}
            <div className={`hidden ${isChatPage ? "lg:flex" : "md:flex"} items-center space-x-4`}>
              {/* Seamless Borderless Guru Selector (left of Language option) */}
              {selectedGuru && location.pathname.startsWith("/chat") && (
                <div ref={guruRef} className="relative">
                  <button
                    type="button"
                    onClick={() => setGuruMenuOpen((o) => !o)}
                    aria-expanded={guruMenuOpen}
                    aria-haspopup="true"
                    title={selectedGuru.name}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-transparent border-0 shadow-none text-gray-200 hover:text-white hover:bg-white/[0.06] cursor-pointer transition-colors focus:outline-none focus-visible:ring-1 focus-visible:ring-purple-400/50 max-w-[200px] lg:max-w-[260px]"
                  >
                    <SafeImage
                      src={guruLogo}
                      alt=""
                      fallbackType="guru"
                      className="w-6 h-6 sm:w-7 sm:h-7 rounded-full object-contain flex-shrink-0 overflow-hidden"
                    />
                    <span className="text-sm font-medium truncate">
                      {selectedGuru.name}
                    </span>
                    <span
                      className="w-2 h-2 rounded-full bg-emerald-400 flex-shrink-0"
                      aria-label="Active"
                    />
                    <ChevronDown
                      className={`w-3.5 h-3.5 text-gray-400 flex-shrink-0 transition-transform duration-150 ${
                        guruMenuOpen ? "rotate-180" : ""
                      }`}
                    />
                  </button>

                  {guruMenuOpen && (
                    <div
                      role="dialog"
                      aria-label="Selected Guru details"
                      className="absolute right-0 mt-2 w-72 bg-gray-900/95 backdrop-blur-md border border-white/10 rounded-xl shadow-2xl p-3.5 z-50"
                    >
                      <div className="flex items-start gap-3">
                        <div className="w-9 h-9 rounded-full bg-purple-600/25 flex items-center justify-center flex-shrink-0">
                          <SafeImage src={guruLogo} alt="" fallbackType="guru" className="w-5 h-5" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-semibold text-white break-words">
                              {selectedGuru.name}
                            </span>
                            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300 bg-emerald-500/15 px-2 py-0.5 rounded-full flex-shrink-0">
                              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                              Active
                            </span>
                          </div>
                          {selectedGuru.subject && (
                            <p className="text-xs text-purple-300/90 mt-0.5 break-words">
                              {selectedGuru.subject}
                            </p>
                          )}
                        </div>
                      </div>

                      {selectedGuru.description && (
                        <p className="mt-2.5 pt-2.5 border-t border-white/10 text-xs text-gray-300 leading-relaxed break-words">
                          {selectedGuru.description}
                        </p>
                      )}

                      {gurus.length > 1 && (
                        <div className="mt-2.5 pt-2.5 border-t border-white/10">
                          <div className="text-[11px] uppercase tracking-wider text-gray-400 mb-1.5">
                            Switch Guru
                          </div>
                          <div className="max-h-40 overflow-y-auto space-y-1">
                            {gurus.map((g) => {
                              const isCurrent = g.id === selectedGuru.id;
                              return (
                                <button
                                  key={g.id}
                                  type="button"
                                  onClick={() => {
                                    selectGuru(g);
                                    setGuruMenuOpen(false);
                                  }}
                                  className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-left text-xs transition-colors ${
                                    isCurrent
                                      ? "bg-purple-500/20 text-white font-medium"
                                      : "text-gray-300 hover:bg-white/5 hover:text-white"
                                  }`}
                                >
                                  <span className="truncate">{g.name}</span>
                                  {isCurrent && (
                                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0 ml-2" />
                                  )}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
              {/* Language Dropdown */}
              <div ref={langRef} className="relative">
                <button
                  onClick={() => setLangMenuOpen((o) => !o)}
                  aria-expanded={langMenuOpen}
                  className="ui-button ui-button--outline px-3"
                >
                  {t('language')}: {i18n.language === 'hi' ? 'हिंदी' : i18n.language === 'mr' ? 'मराठी' : 'English'}
                </button>
                {langMenuOpen && (
                  <div className="ui-nav-popover absolute right-0 z-50 mt-2 w-40 p-1.5">
                    <button
                      aria-pressed={currentLanguage === 'en'}
                      onClick={() => { i18n.changeLanguage('en'); localStorage.setItem('i18nextLng','en'); setLangMenuOpen(false); }}
                      className="ui-nav-item w-full px-3 py-2 text-left text-sm"
                    >
                      English
                    </button>
                    <button
                      lang="hi"
                      aria-pressed={currentLanguage === 'hi'}
                      onClick={() => { i18n.changeLanguage('hi'); localStorage.setItem('i18nextLng','hi'); setLangMenuOpen(false); }}
                      className="ui-nav-item w-full px-3 py-2 text-left text-sm"
                    >
                      हिंदी
                    </button>
                    <button
                      lang="mr"
                      aria-pressed={currentLanguage === 'mr'}
                      onClick={() => { i18n.changeLanguage('mr'); localStorage.setItem('i18nextLng','mr'); setLangMenuOpen(false); }}
                      className="ui-nav-item w-full px-3 py-2 text-left text-sm"
                    >
                      मराठी
                    </button>
                  </div>
                )}
              </div>
                            {/* Cosmos Theme Toggle (Purple Universe <-> Black Universe) */}
              <button
                onClick={toggleTheme}
                className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-gray-200 hover:text-white bg-white/5 hover:bg-white/10 border border-white/10 transition-all duration-200"
                title={theme === "black" ? "Switch to Cosmic Purple Universe" : "Switch to Deep Black Universe"}
                aria-label="Toggle Cosmos Universe Theme"
              >
                {theme === "black" ? (
                  <>
                    <Moon className="w-3.5 h-3.5 text-cyan-400" />
                    <span className="hidden sm:inline">Black Universe</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5 text-purple-400" />
                    <span className="hidden sm:inline">Purple Cosmos</span>
                  </>
                )}
              </button>

              {/* Helper UI toggle */}
              <div className="flex items-center gap-2 text-xs text-gray-300">
                <span>{t('helper')}</span>
                <button
                  onClick={() => setHelper(!helperEnabled)}
                  aria-pressed={helperEnabled}
                  className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none border ${helperEnabled ? 'bg-purple-600 border-purple-500' : 'bg-gray-700 border-gray-600'}`}
                  title={helperEnabled ? t('disableHelperUI') : t('enableHelperUI')}
                >
                  <span
                    className={`inline-block h-4 w-4 transform bg-white rounded-full transition-transform duration-200 ${helperEnabled ? 'translate-x-6' : 'translate-x-1'}`}
                  />
                </button>
              </div>
              {/* About Link */}
              <Link
                to="/about"
                aria-current={isAboutPage ? "page" : undefined}
                className="ui-nav-item flex items-center gap-2 px-3 py-2 text-sm font-medium"
              >
                <FontAwesomeIcon icon={faInfoCircle} className="text-sm" aria-hidden="true" />
                <span>{t('about')}</span>
              </Link>
              {/* Homepage Auth Buttons */}
              {isHomePage && !isLoggedIn && !isChatStarted && (
                <div className="flex items-center space-x-3">
                  <BubblyButton
                    onClick={() => navigate("/login")}
                    variant="primary"
                    className="px-6 py-2.5 font-medium text-sm flex items-center justify-center"
                  >
                    {t('login')}
                  </BubblyButton>
                  <BubblyButton
                    onClick={() => navigate("/signup")}
                    variant="secondary"
                    className="px-6 py-2.5 font-medium text-sm flex items-center justify-center"
                  >
                    {t('signup')}
                  </BubblyButton>
                </div>
              )}

              {/* Chat Page - Only keep essential navbar items */}
              {isChatPage && (
                <>
                  <Link to="/tools" className="ui-nav-item flex items-center gap-2 px-3 py-2 text-sm font-medium">
                    <FontAwesomeIcon icon={faTools} aria-hidden="true" />
                    Tools
                  </Link>
                  {/* User Authentication Section */}
                  {isLoggedIn ? (
                    <div ref={userRef} className="relative">
                      <button
                        onClick={toggleUserDropdown}
                        className="flex items-center space-x-2 p-1 rounded-full hover:bg-gray-800/50 transition-colors"
                      >
                        <SafeImage
                          src={userimage}
                          alt="User Avatar"
                          fallbackType="user"
                          className="w-8 h-8 rounded-full object-cover border-2 border-gray-600"
                        />
                      </button>
                      {userDropdownOpen && (
                        <div className="ui-nav-popover absolute right-0 top-full mt-2 w-48 p-1.5">
                          <button
                            onClick={onLogout}
                            className="ui-nav-item flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-[var(--ui-error)]"
                          >
                            <FontAwesomeIcon icon={faSignOutAlt} className="text-sm" />
                            <span>{t('logout')}</span>
                          </button>
                        </div>
                      )}
                    </div>
                  ) : (
                    <BubblyButton
                      onClick={() => navigate("/login")}
                      variant="primary"
                      className="flex items-center justify-center space-x-2 px-5 py-2.5 font-medium text-sm"
                    >
                      <FontAwesomeIcon icon={faSignInAlt} className="text-sm" />
                      <span>{t('login')}</span>
                    </BubblyButton>
                  )}
                </>
              )}
            </div>

            {/* Mobile Menu Button */}
            <div className={`${compactNavClass} relative z-50`}>
              <button
                ref={mobileMenuButtonRef}
                onClick={(e) => {
                  e.stopPropagation();
                  setMobileMenuOpen(!mobileMenuOpen);
                }}
                className="ui-button ui-button--icon ui-button--outline touch-target relative z-50 min-h-12 min-w-12"
                aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
                aria-expanded={mobileMenuOpen}
                aria-controls={mobileMenuId}
                type="button"
                style={{ touchAction: 'manipulation', userSelect: 'none' }}
              >
                <FontAwesomeIcon
                  icon={mobileMenuOpen ? faTimes : faBars}
                  className="pointer-events-none text-lg"
                />
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Menu */}
        <div
          id={mobileMenuId}
          ref={mobileMenuRef}
          hidden={!mobileMenuOpen}
          className={`${compactNavClass} ui-nav-panel mobile-menu-safe-area ${isChatPage ? "workspace-drawer" : ""}`}
        >
          {mobileMenuOpen && (
            <div className={`mobile-scroll max-h-[calc(100dvh-5rem)] space-y-3 overflow-y-auto px-4 py-3 sm:px-6 ${isChatPage ? "workspace-drawer-scroll" : ""}`}>

              {/* Language Selector - Mobile */}
              <div className={`ui-card flex w-full items-center justify-between px-3 py-2 ${isChatPage || isPublicPage ? "flex-wrap gap-2" : ""}`}>
                <div className="text-sm text-gray-300">{t('language')}</div>
                <div className="flex flex-wrap gap-2">
                  <button
                    aria-pressed={currentLanguage === 'en'}
                    onClick={() => { i18n.changeLanguage('en'); try { localStorage.setItem('i18nextLng','en'); } catch {} }}
                    className="ui-button ui-button--outline px-3"
                  >
                    English
                  </button>
                  <button
                    lang="hi"
                    aria-pressed={currentLanguage === 'hi'}
                    onClick={() => { i18n.changeLanguage('hi'); try { localStorage.setItem('i18nextLng','hi'); } catch {} }}
                    className="ui-button ui-button--outline px-3"
                  >
                    हिंदी
                  </button>
                  <button
                    lang="mr"
                    aria-pressed={currentLanguage === 'mr'}
                    onClick={() => { i18n.changeLanguage('mr'); try { localStorage.setItem('i18nextLng','mr'); } catch {} }}
                    className="ui-button ui-button--outline px-3"
                  >
                    मराठी
                  </button>
                </div>
              </div>



              {/* Chat Page Mobile - Include sidebar content */}
              {isChatPage && (
                <div className="space-y-4">
                  {selectedGuru && onCreateNewChat && (
                    <BubblyButton
                      onClick={() => {
                        onCreateNewChat();
                        setMobileMenuOpen(false);
                      }}
                      variant="primary"
                      disabled={isCreatingChat}
                      className="workspace-new-chat w-full"
                    >
                      <FontAwesomeIcon icon={faComments} aria-hidden="true" />
                      {isCreatingChat ? t('creating') : t('newChat')}
                    </BubblyButton>
                  )}
                  <div className="workspace-tabs" role="group" aria-label={t('navigation')}>
                    <button type="button" onClick={() => setActiveSection('gurus')} aria-pressed={activeSection === 'gurus'}>
                      <img src={guruLogo} alt="" /> {t('gurus')}
                    </button>
                    <button type="button" onClick={() => setActiveSection('chats')} aria-pressed={activeSection === 'chats'}>
                      <FontAwesomeIcon icon={faComments} aria-hidden="true" /> {t('chats')}
                    </button>
                    <Link to="/tools" onClick={() => setMobileMenuOpen(false)}>
                      <FontAwesomeIcon icon={faTools} aria-hidden="true" /> {t('workspace.tools')}
                    </Link>
                  </div>

                  {/* Gurus Section */}
                  {activeSection === 'gurus' && (
                    <div className="space-y-3">
                      {/* Onboarding banners */}
                      {showOnboardingMobile && gurus.length === 0 && !showCreateForm && (
                        <div className="bg-purple-500/10 border border-purple-400/30 text-purple-200 text-xs p-3 rounded-lg flex items-start justify-between gap-3">
                          <div>
                            <div className="font-semibold">Getting started</div>
                            <div>Step 1: Tap "Create Guru" to begin.</div>
                          </div>
                          <button
                            onClick={() => { try { localStorage.setItem('guruOnboardingDismissed','true'); } catch {} setShowOnboardingMobile(false); }}
                            className="text-[11px] text-purple-300 hover:text-white underline"
                          >
                            Hide tips
                          </button>
                        </div>
                      )}
                      {!showOnboardingMobile && gurus.length === 0 && !showCreateForm && (
                        <div className="bg-purple-500/5 border border-purple-400/20 text-purple-200 text-[11px] p-2 rounded-lg flex items-center justify-between gap-3">
                          <span>New here? Show tips again.</span>
                          <button
                            onClick={() => { try { localStorage.setItem('guruOnboardingDismissed','false'); } catch {} setShowOnboardingMobile(true); }}
                            className="text-[11px] text-purple-300 hover:text-white underline"
                          >
                            Show tips
                          </button>
                        </div>
                      )}

                      {/* Action Button (only when form is hidden) */}
                      {!showCreateForm && (
                        <div className="flex gap-2">
                          <BubblyButton
                            onClick={() => setShowCreateForm(true)}
                            variant="primary"
                            className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 font-medium text-sm ${showOnboardingMobile && gurus.length === 0 ? 'ring-2 ring-purple-400 shadow-purple-500/30 shadow-lg' : ''}`}
                          >
                            <span>{t('createGuru')}</span>
                          </BubblyButton>
                        </div>
                      )}

                      {/* Create Guru Form with templates carousel */}
                      {showCreateForm && (
                        <div className="bg-gray-800/50 rounded-lg p-4 border border-gray-700">
                          <div className="flex items-center justify-between mb-3">
                            <h3 className="text-white font-medium text-sm">Create New Guru</h3>
                            {showOnboardingMobile && (
                              <button
                                onClick={() => { try { localStorage.setItem('guruOnboardingDismissed','true'); } catch {} setShowOnboardingMobile(false); }}
                                className="text-[11px] text-purple-300 hover:text-white underline"
                              >
                                Hide tips
                              </button>
                            )}
                          </div>

                          {/* Templates header */}
                          <div className="mb-3">
                            <div className="flex items-center justify-between mb-2">
                              <div className="text-purple-200 text-[11px]">Quick start templates</div>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => setShowPresetsMobile((prev) => !prev)}
                                  className="text-[11px] text-purple-300 hover:text-white underline"
                                >
                                  {showPresetsMobile ? 'Hide' : 'Show'}
                                </button>
                                {showPresetsMobile && (
                                  <div className="hidden sm:flex items-center gap-1">
                                    <button
                                      type="button"
                                      onClick={() => scrollPresetsMobile('left')}
                                      className="p-1.5 rounded-full bg-black/30 hover:bg-black/50 border border-purple-400/30 text-purple-200 hover:text-white transition-colors"
                                      aria-label="Previous templates"
                                    >
                                      <FontAwesomeIcon icon={faChevronLeft} className="text-xs" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => scrollPresetsMobile('right')}
                                      className="p-1.5 rounded-full bg-black/30 hover:bg-black/50 border border-purple-400/30 text-purple-200 hover:text-white transition-colors"
                                      aria-label="Next templates"
                                    >
                                      <FontAwesomeIcon icon={faChevronRight} className="text-xs" />
                                    </button>
                                  </div>
                                )}
                              </div>
                            </div>

                            {showPresetsMobile && (
                              <div className="relative">
                                <div
                                  ref={presetsScrollRefMobile}
                                  className="flex gap-2 overflow-x-auto pr-1"
                                  style={{ scrollBehavior: 'smooth' }}
                                >
                                  {guruPresets.map((p, idx) => (
                                    <button
                                      key={idx}
                                      type="button"
                                      onClick={() => setGuruFormData({ name: p.name, subject: p.subject, description: p.description })}
                                      className="min-w-[220px] group relative p-3 rounded-lg border border-purple-400/30 bg-white/5 hover:bg-white/10 hover:border-purple-400/60 transition-all text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-400/50"
                                      title={`${p.name} — ${p.subject}`}
                                      aria-label={`Use ${p.name} template`}
                                    >
                                      <div className="flex items-start gap-3">
                                        <div className="text-lg leading-none">{p.emoji}</div>
                                        <div className="min-w-0">
                                          <div className="text-white text-sm font-medium truncate">{p.name}</div>
                                          <div className="text-purple-200 text-[11px] truncate">{p.subject}</div>
                                          {p.tagline && (
                                            <div className="text-gray-400 text-[11px] mt-1 line-clamp-2">{p.tagline}</div>
                                          )}
                                        </div>
                                      </div>
                                    </button>
                                  ))}
                                </div>
                                {/* Bottom navigation controls for small screens */}
                                <div className="flex justify-center gap-2 mt-2 sm:hidden">
                                  <button
                                    type="button"
                                    onClick={() => scrollPresetsMobile('left')}
                                    className="px-3 py-1.5 rounded-full bg-black/30 hover:bg-black/50 border border-purple-400/30 text-purple-200 hover:text-white transition-colors"
                                    aria-label="Previous templates"
                                  >
                                    <FontAwesomeIcon icon={faChevronLeft} className="text-xs" />
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => scrollPresetsMobile('right')}
                                    className="px-3 py-1.5 rounded-full bg-black/30 hover:bg-black/50 border border-purple-400/30 text-purple-200 hover:text-white transition-colors"
                                    aria-label="Next templates"
                                  >
                                    <FontAwesomeIcon icon={faChevronRight} className="text-xs" />
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>

                          {/* Form content */}
                          <div className="space-y-2">
                            <label htmlFor={mobileMenuId + "-guru-name"} className="block text-purple-200 text-xs font-medium">Guru Name *</label>
                            {showOnboardingMobile && gurus.length === 0 && (
                              <p className="text-[11px] text-purple-300">Step 2: Give your guru a clear, memorable name.</p>
                            )}
                            <input
                              type="text"
                              placeholder="Enter guru name"
                              id={mobileMenuId + "-guru-name"}
                              value={guruFormData.name}
                              onChange={(e) => setGuruFormData(prev => ({ ...prev, name: e.target.value }))}
                              className={`w-full px-3 py-2 bg-gray-700 text-white rounded-lg text-sm border border-gray-600 focus:border-purple-400 focus:outline-none ${showOnboardingMobile && gurus.length === 0 ? 'ring-2 ring-purple-400/60' : ''}`}
                            />

                            <label htmlFor={mobileMenuId + "-guru-subject"} className="block text-purple-200 text-xs font-medium mt-2">Subject/Expertise *</label>
                            {showOnboardingMobile && gurus.length === 0 && (
                              <p className="text-[11px] text-purple-300">Step 3: Specify the subject or expertise (e.g., Math, Physics, Programming).</p>
                            )}
                            <input
                              type="text"
                              placeholder="e.g., Math, Physics, Programming"
                              id={mobileMenuId + "-guru-subject"}
                              value={guruFormData.subject}
                              onChange={(e) => setGuruFormData(prev => ({ ...prev, subject: e.target.value }))}
                              className={`w-full px-3 py-2 bg-gray-700 text-white rounded-lg text-sm border border-gray-600 focus:border-purple-400 focus:outline-none ${showOnboardingMobile && gurus.length === 0 ? 'ring-2 ring-purple-400/60' : ''}`}
                            />

                            <label htmlFor={mobileMenuId + "-guru-description"} className="block text-purple-200 text-xs font-medium mt-2">Description *</label>
                            {showOnboardingMobile && gurus.length === 0 && (
                              <p className="text-[11px] text-purple-300">Step 4: Describe your guru's style and what it should help with.</p>
                            )}
                            <textarea
                              placeholder="Describe your guru's personality"
                              rows={3}
                              id={mobileMenuId + "-guru-description"}
                              value={guruFormData.description}
                              onChange={(e) => setGuruFormData(prev => ({ ...prev, description: e.target.value }))}
                              className={`w-full px-3 py-2 bg-gray-700 text-white rounded-lg text-sm border border-gray-600 focus:border-purple-400 focus:outline-none resize-none ${showOnboardingMobile && gurus.length === 0 ? 'ring-2 ring-purple-400/60' : ''}`}
                            />

                            {showOnboardingMobile && gurus.length === 0 && (
                              <div className="text-purple-200 text-xs mt-1">Step 5: Tap "Create" to finish.</div>
                            )}

                            <div className="flex gap-2 pt-2">
                              <BubblyButton
                                onClick={handleCreateGuru}
                                variant="primary"
                                className={`flex-1 py-2 text-sm ${showOnboardingMobile && gurus.length === 0 ? 'ring-2 ring-purple-400 shadow-purple-500/30 shadow-lg' : ''}`}
                                disabled={!guruFormData.name.trim() || !guruFormData.subject.trim() || !guruFormData.description.trim()}
                              >
                                Create
                              </BubblyButton>
                              <button
                                onClick={() => {
                                  setShowCreateForm(false);
                                  setGuruFormData({ name: '', subject: '', description: '' });
                                }}
                                className="flex-1 py-2 text-sm bg-gray-600 hover:bg-gray-500 text-white rounded-lg transition-colors"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        </div>
                      )}

                      <div className="workspace-records">
                        {gurus.map((guru) => (
                          <div key={guru.id} className="workspace-record" data-selected={selectedGuru?.id === guru.id}>
                            <button type="button" className="workspace-record-main"
                              aria-label={`${t('workspace.chooseGuru')}: ${guru.name}, ${guru.subject}`}
                              aria-pressed={selectedGuru?.id === guru.id}
                              onClick={() => {
                                selectGuru(guru);
                                setMobileMenuOpen(false);
                                mobileMenuButtonRef.current?.focus();
                              }}>
                              <span className="workspace-icon"><img src={guruLogo} alt="" /></span>
                              <span className="workspace-record-copy">
                                <strong>{guru.name}</strong><span>{guru.subject}</span>
                              </span>
                            </button>
                            <button type="button" className="workspace-icon-action workspace-icon-action--danger"
                              aria-label={`${t('workspace.deleteGuru')}: ${guru.name}`}
                              onClick={(e) => {
                                e.stopPropagation();
                                showDeleteConfirmation('deleteGuru', guru.id, guru.name, () => removeGuru(guru.id));
                              }}>
                              <FontAwesomeIcon icon={faTrash} aria-hidden="true" />
                            </button>
                          </div>
                        ))}
                        {gurus.length === 0 && (
                          <div className="workspace-list-empty">
                            <strong>{t('workspace.noGurus')}</strong>
                            <p>{t('workspace.firstGuruHelp')}</p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Chats Section */}
                  {activeSection === 'chats' && (
                    <div className="space-y-3">
                      <div className="workspace-records">
                        {selectedGuru && visibleChats.length > 0 ? (
                          visibleChats.map((chat) => (
                            <div key={chat.id} className="workspace-record" data-selected={currentChatId === chat.id}>
                              {editingChat === chat.id ? (
                                <input
                                  type="text"
                                  aria-label={t('workspace.renameChat')}
                                  value={editingChatName}
                                  onChange={(e) => setEditingChatName(e.target.value)}
                                  onBlur={() => {
                                    if (editingChatName.trim()) {
                                      renameChat(chat.id, editingChatName.trim());
                                    }
                                    setEditingChat(null);
                                  }}
                                  onKeyDown={(e) => {
                                    if (e.key === 'Enter') {
                                      if (editingChatName.trim()) {
                                        renameChat(chat.id, editingChatName.trim());
                                      }
                                      setEditingChat(null);
                                    } else if (e.key === 'Escape') {
                                      e.preventDefault();
                                      setEditingChat(null);
                                    }
                                  }}
                                  className="ui-input workspace-inline-rename"
                                  autoFocus
                                />
                              ) : (
                                <button type="button" className="workspace-record-main"
                                  title={chat.title}
                                  aria-current={currentChatId === chat.id || undefined}
                                  onClick={() => {
                                    selectChat(chat.id);
                                    setMobileMenuOpen(false);
                                    mobileMenuButtonRef.current?.focus();
                                  }}>
                                  <span className="workspace-record-copy">
                                    <strong>{chat.title}</strong>
                                    <span>{new Date(chat.createdAt).toLocaleDateString()}</span>
                                  </span>
                                </button>
                              )}
                              <div className="workspace-record-actions">
                                <button type="button" className="workspace-icon-action"
                                  aria-label={`${t('workspace.renameChat')}: ${chat.title}`}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setEditingChat(chat.id);
                                    setEditingChatName(chat.title);
                                  }}>
                                  <FontAwesomeIcon icon={faEdit} aria-hidden="true" />
                                </button>
                                <button type="button" className="workspace-icon-action workspace-icon-action--danger"
                                  aria-label={`${t('workspace.deleteChat')}: ${chat.title}`}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    showDeleteConfirmation('deleteChat', chat.id, chat.title, () => deleteChat(chat.id));
                                  }}>
                                  <FontAwesomeIcon icon={faTrash} aria-hidden="true" />
                                </button>
                              </div>
                            </div>
                          ))
                        ) : (
                          <div className="workspace-list-empty">
                            <strong>{t('workspace.noHistory')}</strong>
                            <p>{t(selectedGuru ? 'workspace.noHistoryHelp' : 'selectGuruFirst')}</p>
                            {!selectedGuru && (
                              <button type="button" className="ui-button ui-button--outline mt-3"
                                onClick={() => setActiveSection('gurus')}>{t('gurus')}</button>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Universal Mobile Navigation - Always visible */}
              <div className="border-t border-gradient-to-r from-purple-500/30 to-blue-500/30 pt-6 mt-6">
                {/* Navigation Header */}
                <div className="mb-4">
                  <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">{t('navigation')}</h3>
                </div>

                {/* Helper UI toggle - Mobile */}
                <div className="w-full px-5 py-3 rounded-xl bg-black/20 border border-purple-500/20 flex items-center justify-between animate-mobile-stagger-1">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 bg-gradient-to-br from-purple-600 to-blue-600 rounded-lg flex items-center justify-center text-white text-xs">UI</div>
                    <div>
                      <div className="font-medium text-sm text-white">Helper UI</div>
                      <div className="text-xs text-gray-400">Enable tips and guidance</div>
                    </div>
                  </div>
                  <button
                    onClick={() => setHelper(!helperEnabled)}
                    aria-pressed={helperEnabled}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none border ${helperEnabled ? 'bg-purple-600 border-purple-500' : 'bg-gray-700 border-gray-600'}`}
                    title={helperEnabled ? 'Disable helper UI' : 'Enable helper UI'}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform bg-white rounded-full transition-transform duration-200 ${helperEnabled ? 'translate-x-6' : 'translate-x-1'}`}
                    />
                  </button>
                </div>

                {/* About Mobile */}
                <Link
                  to="/about"
                  aria-current={isAboutPage ? "page" : undefined}
                  onClick={() => setMobileMenuOpen(false)}
                  className="ui-nav-item mb-3 flex w-full items-center gap-3 px-4 py-3 text-left"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--ui-raised)]">
                    <FontAwesomeIcon icon={faInfoCircle} className="text-white text-sm" />
                  </div>
                  <div>
                    <span className="font-medium">{t('about')}</span>
                    <p className="text-xs text-gray-400 mt-0.5">{t('learnMoreAbout')}</p>
                  </div>
                </Link>

                {/* Authentication Section Header */}
                <div className="mb-4 mt-6">
                  <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">{t('account')}</h3>
                </div>

                {/* Mobile Authentication Section - Always visible */}
                {isLoggedIn ? (
                  <button
                    onClick={() => {
                      onLogout();
                      setMobileMenuOpen(false);
                    }}
                    className="w-full px-5 py-4 text-red-400 hover:bg-gradient-to-r hover:from-red-600/20 hover:to-red-500/20 rounded-xl transition-all duration-300 text-left flex items-center space-x-4 group border border-transparent hover:border-red-500/30 animate-mobile-stagger-2"
                  >
                    <div className="w-10 h-10 bg-gradient-to-br from-red-500 to-red-600 rounded-lg flex items-center justify-center group-hover:scale-110 transition-transform duration-300">
                      <FontAwesomeIcon icon={faSignOutAlt} className="text-white text-sm" />
                    </div>
                    <div>
                      <span className="font-medium">{t('logout')}</span>
                      <p className="text-xs text-red-300 mt-0.5">{t('signOutOfYourAccount')}</p>
                    </div>
                  </button>
                ) : (
                  <div className="space-y-3">
                    <button
                      onClick={() => {
                        navigate("/login");
                        setMobileMenuOpen(false);
                      }}
                      className="ui-button ui-button--primary w-full justify-start gap-3 px-4 py-3 text-left"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/15">
                        <FontAwesomeIcon icon={faSignInAlt} className="text-white text-sm" />
                      </div>
                      <div>
                        <span className="font-semibold">{t('login')}</span>
                        <p className="text-xs text-purple-100 mt-0.5">{t('accessYourAccount')}</p>
                      </div>
                    </button>
                    <button
                      onClick={() => {
                        navigate("/signup");
                        setMobileMenuOpen(false);
                      }}
                      className="ui-button ui-button--secondary w-full justify-start gap-3 px-4 py-3 text-left"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/15">
                        <FontAwesomeIcon icon={faUserPlus} className="text-white text-sm" />
                      </div>
                      <div>
                        <span className="font-semibold">{t('signup')}</span>
                        <p className="ui-muted mt-0.5 text-xs">{t('createNewAccount')}</p>
                      </div>
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </nav>

      {/* Confirmation Modal */}
      {showConfirmModal && confirmAction && (
        <ConfirmationModal
          isOpen={showConfirmModal}
          onClose={handleCancelDelete}
          onConfirm={handleConfirmDelete}
          closeOnBackdrop={false}
          showCloseButton={false}
          title={confirmAction.type === 'deleteGuru' ? 'Delete Guru' : 'Delete Chat'}
          message={
            <>
              Are you sure you want to delete{' '}
              <span className="font-medium text-white">"{confirmAction.name}"</span>?
              {confirmAction.type === 'deleteGuru' && (
                <span className="block mt-1 text-gray-400 text-xs">
                  This will also delete all associated chats.
                </span>
              )}
            </>
          }
        />
      )}
    </>
  );
};

export default Navbar;
