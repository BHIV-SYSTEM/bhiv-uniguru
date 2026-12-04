import { eventBus } from './eventBus.js';
import { readMitraCredential } from './mitraCredentials.js';

/**
 * ContextStore — localStorage-backed companion state with v5 session support.
 */
export class ContextStore {
  constructor() {
    if (typeof window !== 'undefined' && window.__mitra_context_store_instance) {
      return window.__mitra_context_store_instance;
    }
    this.storageKey = 'mitra_context_store';
    if (typeof window !== 'undefined') {
      window.__mitra_context_store_instance = this;
    }
    this.state = this.loadState();

    eventBus.on('context.updated', (newState) => {
      this.state = { ...this.state, ...newState };
      this.saveState();
    });
  }

  loadState() {
    try {
      const stored = localStorage.getItem(this.storageKey);
      if (stored) {
        const parsed = JSON.parse(stored);
        return {
          history: [],
          dockMode: 'floating',
          replays: [],
          avatar: null,
          position: null,
          sessionId: null,
          userId: null,
          userEmail: null,
          windowState: 'minimized',
          ...parsed
        };
      }
    } catch (e) {
      console.warn('[MITRA] Failed to load context from localStorage', e);
    }
    return {
      history: [],
      dockMode: 'floating',
      replays: [],
      avatar: null,
      position: null,
      sessionId: null,
      userId: null,
      userEmail: null,
      windowState: 'minimized',
    };
  }

  saveState() {
    try {
      const stateToSave = { ...this.state };
      if (stateToSave.avatar && stateToSave.avatar.length > 500 * 1024) {
        stateToSave.avatar = 'indexed_db_asset';
      }
      localStorage.setItem(this.storageKey, JSON.stringify(stateToSave));
      eventBus.emit('context.saved', { timestamp: new Date().toISOString() });
    } catch (e) {
      console.warn('[MITRA] Failed to save context to localStorage', e);
    }
  }

  // ─── Reset / Clear Methods ──────────────────────────────────────────────────

  clearHistory() {
    this.state.history = [];
    this.saveState();
    eventBus.emit('context.cleared', { type: 'history' });
  }

  resetAll() {
    this.state = {
      history: [],
      dockMode: 'floating',
      replays: [],
      avatar: null,
      position: null,
      sessionId: null,
      userId: null,
    };
    try {
      localStorage.removeItem(this.storageKey);
    } catch (e) {
      // Non-fatal
    }
    eventBus.emit('context.cleared', { type: 'all' });
  }

  // ─── v5 Session & User ID ───────────────────────────────────────────────────

  setSessionId(id, userId = this.getUserId()) {
    if (id && (!userId || userId !== this.getUserId())) return;
    this.state.sessionId = id || null;
    this.state.sessionUserId = id ? userId : null;
    this.saveState();
  }

  getSessionId() {
    const userId = this.getUserId();
    return userId && this.state.sessionUserId === userId ? this.state.sessionId || null : null;
  }

  setUserId(id) {
    // An explicit embed identity applies to this mount only.
    this.explicitUserId = id || null;
  }

  setGuestUserId(id) {
    this.state.guestUserId = id || null;
    const userId = this.getUserId();
    if (!userId || this.state.sessionUserId !== userId) {
      this.state.sessionId = null;
      this.state.sessionUserId = null;
    }
    this.saveState();
  }

  getUserId() {
    if (this.explicitUserId) return this.explicitUserId;
    const claims = readMitraCredential()?.claims;
    return claims ? claims.user_id || claims.id || claims.sub || this.state.guestUserId || null : null;
  }

  // ── v5 User Email & Calendar Identity ──────────────────────────────────────

  setUserEmail(email) {
    this.state.userEmail = email ? email.trim() : null;
    if (this.state.userEmail) {
      try { localStorage.setItem('mitra_user_email', this.state.userEmail); } catch (e) {}
    }
    this.saveState();
  }

  getUserEmail() {
    const claims = readMitraCredential()?.claims;
    return this.state.userEmail
      || (typeof localStorage !== 'undefined' ? localStorage.getItem('mitra_user_email') : null)
      || claims?.email
      || claims?.user_email
      || 'ashwini@blackholeinfiverse.com';
  }

  // ─── History ────────────────────────────────────────────────────────────────

  addMessage(role, text, metadata = {}) {
    this.state.history.push({
      role,
      text,
      timestamp: new Date().toISOString(),
      ...metadata
    });
    this.saveState();
  }

  getHistory() {
    return this.state.history || [];
  }

  // ─── Replays ────────────────────────────────────────────────────────────────

  addReplay(replayItem) {
    if (!this.state.replays) this.state.replays = [];
    this.state.replays.push(replayItem);
    this.saveState();
    eventBus.emit('replay.generated', replayItem);
  }

  getReplays() {
    return this.state.replays || [];
  }

  // ─── Dock Mode ──────────────────────────────────────────────────────────────

  setDockMode(mode) {
    if (!mode) return;
    const validMode = (mode === 'left' || mode === 'right' || mode === 'floating') ? mode : 'floating';
    this.state.dockMode = validMode;
    this.saveState();
  }

  getDockMode() {
    return this.state.dockMode || 'floating';
  }

  // ─── Avatar ─────────────────────────────────────────────────────────────────

  setAvatar(avatarDataUrl) {
    this.state.avatar = avatarDataUrl;
    try {
      if (typeof localStorage !== 'undefined') {
        if (avatarDataUrl && avatarDataUrl !== 'default' && avatarDataUrl.length > 20) {
          if (avatarDataUrl.length < 500 * 1024) {
            localStorage.setItem('mitra_avatar_custom', avatarDataUrl);
            localStorage.setItem('mitra_custom_avatar', avatarDataUrl);
            localStorage.setItem('mitra_avatar_data_url', avatarDataUrl);
          } else {
            localStorage.setItem('mitra_companion_asset_indexed', 'true');
          }
        } else {
          localStorage.removeItem('mitra_avatar_data_url');
          localStorage.removeItem('mitra_avatar_custom');
          localStorage.removeItem('mitra_custom_avatar');
          localStorage.removeItem('mitra_companion_asset');
        }
      }
    } catch (e) {
      console.warn('[ContextStore] Non-critical localStorage avatar set skipped:', e);
    }
    this.saveState();
    try {
      eventBus.emit('avatar.changed', { avatar: avatarDataUrl });
    } catch (e) {
      console.error('[ContextStore] Failed to emit avatar.changed:', e);
    }
  }

  getAvatar() {
    return this.state.avatar || (typeof localStorage !== 'undefined' ? (localStorage.getItem('mitra_avatar_custom') || localStorage.getItem('mitra_custom_avatar') || localStorage.getItem('mitra_avatar_data_url')) : null);
  }

  // ─── Window State ────────────────────────────────────────────────────────────

  setWindowState(state) {
    if (!state) return;
    this.state.windowState = state === 'expanded' ? 'expanded' : 'minimized';
    this.saveState();
  }

  getWindowState() {
    return this.state.windowState || 'minimized';
  }

  // ─── Position ───────────────────────────────────────────────────────────────

  setPosition(position) {
    if (!position || position.left == null || position.top == null) return;
    this.state.position = position;
    this.saveState();
    eventBus.emit('position.changed', { position });
  }

  // ─── Host App & Page Context ────────────────────────────────────────────────
  getHostApp() {
    const pathname = typeof window !== 'undefined' ? window.location.pathname || '' : '';
    if (pathname.includes('/pages/samachar')) return 'samachar';
    if (pathname.includes('/pages/uniguru')) return 'uniguru';
    if (pathname.includes('/pages/gurukul')) return 'gurukul';
    if (pathname.includes('/pages/samruddhi')) return 'samruddhi';
    if (pathname.includes('/pages/setu')) return 'setu';
    if (pathname.includes('/pages/niyantran')) return 'niyantran';
    if (pathname.includes('/pages/artha')) return 'artha';
    return 'dashboard';
  }

  getCurrentPage() {
    return typeof window !== 'undefined' ? window.location.pathname || 'index.html' : 'index.html';
  }

  getPosition() {
    return this.state.position || null;
  }
}

export const contextStore = (typeof window !== 'undefined' && window.__mitra_context_store_instance) ? window.__mitra_context_store_instance : new ContextStore();
