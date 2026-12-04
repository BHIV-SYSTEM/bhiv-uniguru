import { eventBus } from './eventBus.js';
import { contextStore } from './contextStore.js';
import { controlPlane, ensureAuthToken, getApiBaseUrl } from './controlPlane.js';
import { readMitraToken } from './mitraCredentials.js';

export class RuntimeService {
  constructor() {
    this.context = contextStore;
    this.status = 'Unknown';
    this.latency = null;
    this.connectionGeneration = 0;
    this.sessionStarted = false;
  }

  connectAll(shouldMonitor = () => true) {
    if (this.pendingConnection) return this.pendingConnection;
    if (this.heartbeat != null) return Promise.resolve(this.status === 'Healthy');

    const generation = this.connectionGeneration;
    const isCurrent = () => this.connectionGeneration === generation && shouldMonitor();
    const connection = this.connectRuntime(isCurrent).finally(() => {
      if (this.pendingConnection === connection) this.pendingConnection = null;
    });
    this.pendingConnection = connection;
    return connection;
  }

  async checkHealth(timeout) {
    const startTime = Date.now();
    try {
      const response = await fetch(`${getApiBaseUrl()}/health`, { signal: AbortSignal.timeout(timeout) });
      if (!response.ok) return { status: 'Disconnected', latency: null };

      const data = await response.json();
      const status = typeof data?.status === 'string' ? data.status.trim().toLowerCase() : '';
      if (status === 'ok' || status === 'healthy') {
        return { status: 'Healthy', latency: `${Date.now() - startTime}ms` };
      }
      if (status === 'degraded') return { status: 'Degraded', latency: null };
      return { status: 'Unknown', latency: null };
    } catch (error) {
      return { status: error instanceof SyntaxError ? 'Unknown' : 'Disconnected', latency: null };
    }
  }

  publishHealth({ status, latency = null }) {
    this.status = status;
    this.latency = latency;
    eventBus.emit('health.changed', { status, latency, runtimeHealth: true });
  }

  async connectRuntime(isCurrent) {
    if (!isCurrent()) return false;
    this.publishHealth({ status: 'Connecting' });
    const health = await this.checkHealth(5000);
    if (!isCurrent()) return false;

    this.publishHealth(health);
    if (health.status === 'Healthy') {
      this.sessionStarted = true;
      await this._initUserSession(isCurrent);
      if (!isCurrent()) return false;
      eventBus.emit('runtime.connected', {});
    }
    this.startHeartbeat();
    return health.status === 'Healthy';
  }

  async _initUserSession(isCurrent) {
    try {
      await ensureAuthToken();
      const userId = contextStore.getUserId();

      if (isCurrent() && userId) await controlPlane.initSession(userId);
    } catch {
      // Non-fatal
    }
  }

  startHeartbeat() {
    if (this.heartbeat != null) return;
    // Track fired reminders to prevent duplicate alerts
    this.firedReminders = this.firedReminders || new Set();

    // Mark existing past reminders as already fired on initial page load
    this.seedExistingReminders();

    const isCurrent = () => this.heartbeat === heartbeat;
    const heartbeat = setInterval(async () => {
      if (!isCurrent()) return;
      const health = await this.checkHealth(6000);
      if (!isCurrent()) return;

      const recovered = this.status !== 'Healthy' && health.status === 'Healthy';
      this.publishHealth(health);
      if (recovered) {
        eventBus.emit('runtime.recovered', {});
        if (!this.sessionStarted) {
          this.sessionStarted = true;
          await this._initUserSession(isCurrent);
          if (!isCurrent()) return;
          eventBus.emit('runtime.connected', {});
        }
      }

      this.checkDueReminders();
      this.checkDueAdvanceCalendarNotifications();
    }, 8000);
    this.heartbeat = heartbeat;
  }

  stopHeartbeat() {
    clearInterval(this.heartbeat);
    this.heartbeat = null;
    this.pendingConnection = null;
    this.connectionGeneration += 1;
    this.sessionStarted = false;
    this.status = 'Unknown';
    this.latency = null;
  }

  async seedExistingReminders() {
    try {
      const headers = { 'Content-Type': 'application/json', 'X-API-Key': 'bhiv-enterprise-key' };
      const token = readMitraToken();
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const userId = this.context.getUserId() || 'anonymous';
      const res = await fetch(`${getApiBaseUrl()}/api/pages/reminders/list?user_id=${encodeURIComponent(userId)}`, { 
        headers,
        signal: AbortSignal.timeout(4000)
      });
      if (!res.ok) return;

      const data = await res.json();
      const reminders = data.reminders || [];
      const nowMs = Date.now();

      // Mark all past reminders existing before current session as already fired
      reminders.forEach(rem => {
        if (!rem.id) return;
        const dueMs = this.normalizeReminderTime(rem.time);
        if (dueMs && dueMs <= nowMs) {
          this.firedReminders.add(rem.id);
        }
      });
    } catch (e) {}
  }

  /**
   * Timezone Normalization Function: Converts ISO, UTC, microsecond timestamps, or HH:MM strings into epoch milliseconds.
   */
  normalizeReminderTime(timeInput) {
    if (!timeInput) return null;
    if (typeof timeInput === 'number') return timeInput;

    let str = String(timeInput).trim();

    // 1. Format: HH:MM or HH:MM:SS
    if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(str)) {
      const parts = str.split(':');
      const d = new Date();
      d.setHours(parseInt(parts[0], 10), parseInt(parts[1], 10), parseInt(parts[2] || 0, 10), 0);
      return d.getTime();
    }

    // 2. ISO timestamp without explicit offset or 'Z', e.g. "2026-08-07T12:00:00.123456"
    // Backend returns UTC timestamps; appending 'Z' forces UTC parsing across all browser locales
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(str) && !str.endsWith('Z') && !/[+-]\d{2}:\d{2}$/.test(str)) {
      str += 'Z';
    }

    const parsedDate = new Date(str);
    const timeMs = parsedDate.getTime();
    return isNaN(timeMs) ? null : timeMs;
  }

  async checkDueReminders() {
    try {
      const headers = { 'Content-Type': 'application/json', 'X-API-Key': 'bhiv-enterprise-key' };
      const token = readMitraToken();
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const userId = this.context.getUserId() || 'anonymous';
      const res = await fetch(`${getApiBaseUrl()}/api/pages/reminders/list?user_id=${encodeURIComponent(userId)}`, { 
        headers,
        signal: AbortSignal.timeout(4000)
      });
      if (!res.ok) return;

      const data = await res.json();
      const reminders = data.reminders || [];
      const nowMs = Date.now();

      reminders.forEach(rem => {
        if (!rem.id || this.firedReminders.has(rem.id)) return;

        const reminderDueMs = this.normalizeReminderTime(rem.time);
        if (!reminderDueMs) return;

        // Due condition: reminder due time has arrived (within 2-minute window of NOW)
        const isStatusActive = !rem.status || rem.status === 'active';
        const isTimeDue = (reminderDueMs <= nowMs + 3000) && ((nowMs - reminderDueMs) <= 120000);

        console.log(`[MITRA DEBUG] Reminder ${rem.id} | rawTime: ${rem.time} | parsedMs: ${reminderDueMs} | nowMs: ${nowMs} | diff: ${nowMs - reminderDueMs} | isTimeDue: ${isTimeDue} | isStatusActive: ${isStatusActive}`);

        if (isStatusActive && isTimeDue) {
          this.firedReminders.add(rem.id);

          const reminderMsg = rem.message || 'Time for scheduled reminder!';
          const alertText = `⏰ REMINDER ALERT: ${reminderMsg}`;

          console.log(`[MITRA] Reminder due detected: ${rem.id} ("${reminderMsg}")`);

          // 1. Emit real-time notification event for chat bubble & toast banner
          eventBus.emit('notification.received', {
            role: 'mitra',
            text: alertText,
            intent: 'reminder_alert',
            suggestedActions: ['✨ Mark Done', '✨ Remind again in 5 mins']
          });

          // 2. Trigger SpeechSynthesis voice alert out loud
          controlPlane.speakText(`Reminder Alert: ${reminderMsg}`);

          // 3. Trigger native browser system notification if granted
          controlPlane.triggerBrowserNotification('⏰ MITRA Reminder Alert', reminderMsg);

          // 4. Also push notification to backend notification list if available
          const userId = contextStore.getUserId();
          if (userId) {
            controlPlane.createNotification(userId, '⏰ Reminder Due', reminderMsg);
          }
        }
      });
    } catch (err) {
      // Non-fatal
    }
  }

  /**
   * Check and fire scheduled 1-day advance calendar notifications
   * Connected to Ashmit's notification ecosystem and native browser/speech alerts.
   */
  checkDueAdvanceCalendarNotifications() {
    try {
      const scheduled = JSON.parse(localStorage.getItem('mitra_scheduled_notifications') || '[]');
      if (!Array.isArray(scheduled) || !scheduled.length) return;
      const nowMs = Date.now();
      let updated = false;

      scheduled.forEach(item => {
        if (!item || item.fired) return;
        const alertTimeMs = new Date(item.alertTime).getTime();
        // If the 1-day advance alert time is reached
        if (alertTimeMs && nowMs >= alertTimeMs) {
          item.fired = true;
          updated = true;

          const title = item.title || '📅 Upcoming Event Alert';
          const msg = item.body || 'Reminder: You have an upcoming scheduled event tomorrow!';

          console.log('[MITRA] 1-Day advance calendar notification fired:', item);

          // 1. Emit notification event for in-app Drawer and Header Badge
          eventBus.emit('notification.received', {
            id: item.id || ('cal_adv_' + Date.now()),
            role: 'mitra',
            title: title,
            text: msg,
            message: msg,
            intent: 'calendar_advance_alert',
            type: 'reminder'
          });

          // 2. Trigger native OS / browser notification if permitted
          if (typeof controlPlane !== 'undefined' && controlPlane.triggerBrowserNotification) {
            controlPlane.triggerBrowserNotification(title, msg);
          } else if (typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted') {
            try { new Notification(title, { body: msg, icon: '/favicon.ico' }); } catch (e) {}
          }

          // 3. Audio / Speech out loud alert
          if (typeof controlPlane !== 'undefined' && controlPlane.speakText) {
            controlPlane.speakText(`${title}. ${msg}`);
          }
        }
      });

      if (updated) {
        localStorage.setItem('mitra_scheduled_notifications', JSON.stringify(scheduled));
      }
    } catch (e) {
      // Non-fatal
    }
  }

  async sendMessage(text, wasVoice = false) {
    if (wasVoice) {
      window.__mitra_last_query_was_voice = true;
    }
    this.context.addMessage('user', text);
    eventBus.emit('user.message_sent', { text });
    eventBus.emit('health.changed', { status: 'Busy' });
    eventBus.emit('runtime.thinking', {});

    try {
      const lowerText = text.toLowerCase().trim();
      // Send normal chat message (let the backend chat endpoint handle NLP for everything, including translation, summarize, and WhatsApp)
      await controlPlane.sendMessage(text);
    } catch (e) {
      // error handled in controlPlane
    } finally {
      eventBus.emit('runtime.idle', {});
    }
  }


  async sendCapabilityRequest(capabilityName, intentName, params = {}) {
    eventBus.emit('health.changed', { status: 'Busy' });

    const startTimestamp = new Date().toLocaleTimeString();
    eventBus.emit('capability.requested',  { capability: capabilityName, timestamp: startTimestamp });
    eventBus.emit('runtime.thinking', {});

    const startTime = Date.now();
    eventBus.emit('capability.started', { capability: capabilityName, timestamp: startTimestamp });

    try {
      if (capabilityName === 'health' && !intentName) {
        const res = await fetch(`${getApiBaseUrl()}/health/system`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const durationMs = Date.now() - startTime;

        eventBus.emit('capability.completed', {
          capability: capabilityName,
          duration: `${durationMs}ms`,
          result: 'System health loaded.',
          data: data,
        });
        contextStore.addReplay({
          timestamp: new Date().toLocaleTimeString(),
          capability: capabilityName,
          status: 'SUCCESS',
          duration: `${durationMs}ms`,
        });

      } else if (capabilityName === 'settings') {
        const durationMs = Date.now() - startTime;
        
        eventBus.emit('settings.open_modal', {});

        eventBus.emit('capability.completed', {
          capability: capabilityName,
          duration: `${durationMs}ms`,
          result: 'Settings opened.',
        });
        contextStore.addReplay({
          timestamp: new Date().toLocaleTimeString(),
          capability: capabilityName,
          status: 'SUCCESS',
          duration: `${durationMs}ms`,
        });
        contextStore.addMessage('mitra', `I have opened the Settings panel for you.`);

      } else if (capabilityName === 'replay' && !intentName) {
        const replays = contextStore.getReplays();
        const durationMs = Date.now() - startTime;
        if (replays.length > 0) {
          const summary = replays
            .slice(-5)
            .map(r => `[${r.timestamp}] ${r.capability} — ${r.status} (${r.duration})`)
            .join('\n');
          eventBus.emit('capability.completed', {
            capability: capabilityName,
            duration: `${durationMs}ms`,
            result: 'Local replay history shown.',
          });
          contextStore.addMessage('mitra', `Last ${Math.min(5, replays.length)} capability runs:\n${summary}`);
        } else {
          throw new Error('No capability replay history available yet. Run some capabilities first.');
        }

      } else {
        // Issue OpenAPI-compliant request through controlPlane
        const data = await controlPlane.sendCapability(capabilityName, intentName, params);
        const durationMs = Date.now() - startTime;
        const durationStr = `${(durationMs / 1000).toFixed(1)}s`;
        const endTimestamp = new Date().toLocaleTimeString();

        const resultSummary = (data.result && data.result.summary) || `Capability [${capabilityName.toUpperCase()}] executed successfully.`;
        const traceId = (data.result && data.result.trace_id) || data.trace_id || null;

        // Capabilities that emit their own chat bubbles via notification.received in controlPlane:
        // summarize, analyze, translate — don't add a duplicate generic capability card.
        const selfReportingCapabilities = new Set(['summarize', 'analyze', 'translate']);

        if (!selfReportingCapabilities.has(capabilityName)) {
          eventBus.emit('capability.completed', {
            capability: capabilityName,
            duration: durationStr,
            result: resultSummary,
            data: data.result || {}
          });
        }

        contextStore.addReplay({
          timestamp: endTimestamp,
          capability: capabilityName,
          status: 'SUCCESS',
          duration: durationStr,
          traceId: traceId,
        });

        // For self-reporting capabilities, contextStore message is added via notification.received handler
        if (!selfReportingCapabilities.has(capabilityName)) {
          contextStore.addMessage('mitra', '', { 
            isCapability: true,
            capabilityName: capabilityName,
            result: resultSummary,
            duration: durationStr,
            data: data.result || data.data || data
          });
        }
      }


    } catch (e) {
      if (e.name === 'AbortError' || e.message.includes('timeout')) {
        eventBus.emit('capability.timed_out', { capability: capabilityName, error: e.message });
      } else {
        eventBus.emit('capability.failed', { capability: capabilityName, error: e.message });
      }
      contextStore.addMessage('mitra', '', {
        isCapability: true,
        capabilityName: capabilityName,
        result: `Failed: ${e.message}`,
        duration: '0ms',
        data: {}
      });
    } finally {
      eventBus.emit('runtime.idle', {});
    }
  }
}

export const runtimeService = new RuntimeService();
