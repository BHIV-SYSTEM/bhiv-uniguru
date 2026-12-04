import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { EventBus } from '../public/mitra/src/services/eventBus.js';
import { Lifecycle } from '../public/mitra/src/services/lifecycle.js';

globalThis.localStorage = {
  getItem: () => null,
  setItem() {},
  removeItem() {},
};
const { RuntimeService } = await import('../public/mitra/src/services/RuntimeService.js');
const { ConversationPanel } = await import('../public/mitra/src/components/ConversationPanel.js');
const { NotificationDrawer } = await import('../public/mitra/src/components/NotificationDrawer.js');
const { CapabilityLauncher } = await import('../public/mitra/src/components/CapabilityLauncher.js');
const { contextStore } = await import('../public/mitra/src/services/contextStore.js');
const { NotificationCenter } = await import('../public/mitra/src/components/NotificationCenter.js');

beforeEach((t) => {
  globalThis.window = new EventTarget();
  window.__MITRA_API_BASE_URL = 'https://mitra-lifecycle.example.test';
  t.mock.method(console, 'log', () => {});
  t.mock.method(globalThis, 'fetch', async () => { throw Error('Unexpected fixture request'); });
});

function deferred() {
  let resolve;
  const promise = new Promise((done) => { resolve = done; });
  return { promise, resolve };
}

function classList() {
  const names = new Set();
  return {
    add: (name) => names.add(name),
    remove: (name) => names.delete(name),
    contains: (name) => names.has(name),
  };
}

test('detached scopes remove their listeners; fresh mounts handle each event once', () => {
  const bus = new EventBus();
  const shared = [];
  bus.on('sample', (payload) => shared.push(payload));
  const seen = [];
  for (let i = 0; i < 4; i++) {
    const lifecycle = new Lifecycle();
    const scoped = lifecycle.bus(bus);
    scoped.on('sample', (payload) => seen.push(payload));
    const browserEvents = [];
    window.addEventListener('sample', () => browserEvents.push(i), { signal: lifecycle.signal });
    bus.emit('sample', i);
    window.dispatchEvent(new Event('sample'));
    assert.equal(bus.listeners.sample.length, 2);
    lifecycle.dispose();
    lifecycle.dispose();
    assert.equal(bus.listeners.sample.length, 1);
    bus.emit('sample', 'detached');
    window.dispatchEvent(new Event('sample'));
    assert.deepEqual(browserEvents, [i]);
  }
  assert.deepEqual(seen, [0, 1, 2, 3]);
  assert.equal(shared.length, 8);
});

test('global hooks restore the active owner and preserve preexisting host handlers', () => {
  const previous = () => 'host';
  Object.defineProperty(window, '__MITRA_EXPAND__', { value: previous, writable: true, configurable: true });
  const first = new Lifecycle();
  const second = new Lifecycle();
  const firstHook = () => 'first';
  const secondHook = () => 'second';
  first.publish('__MITRA_EXPAND__', firstHook);
  second.publish('__MITRA_EXPAND__', secondHook);
  first.dispose();
  assert.equal(window.__MITRA_EXPAND__, secondHook);
  second.dispose();
  assert.equal(window.__MITRA_EXPAND__, previous);
  const third = new Lifecycle();
  third.publish('__MITRA_EXPAND__', firstHook);
  window.__MITRA_EXPAND__ = secondHook;
  third.dispose();
  assert.equal(window.__MITRA_EXPAND__, secondHook);
});

test('dispose cancels owned timeouts and frames and skips callbacks already queued', (t) => {
  const lifecycle = new Lifecycle();
  const timerCallbacks = new Map();
  const frameCallbacks = new Map();
  let next = 0;
  const callback = t.mock.fn();
  t.mock.method(globalThis, 'setTimeout', (fn) => { timerCallbacks.set(++next, fn); return next; });
  const clearTimer = t.mock.method(globalThis, 'clearTimeout', (id) => timerCallbacks.delete(id));
  globalThis.requestAnimationFrame = (fn) => { frameCallbacks.set(++next, fn); return next; };
  globalThis.cancelAnimationFrame = (id) => frameCallbacks.delete(id);
  lifecycle.timeout(callback, 20);
  lifecycle.frame(callback);
  const queued = [...timerCallbacks.values(), ...frameCallbacks.values()];
  lifecycle.dispose();
  assert.equal(clearTimer.mock.callCount(), 1);
  assert.equal(timerCallbacks.size, 0);
  assert.equal(frameCallbacks.size, 0);
  queued.forEach((run) => run());
  assert.equal(callback.mock.callCount(), 0);
  delete globalThis.requestAnimationFrame;
  delete globalThis.cancelAnimationFrame;
});

test('concurrent startup uses one connection; a detached startup cannot begin monitoring', async (t) => {
  const runtime = new RuntimeService();
  const health = deferred();
  globalThis.fetch.mock.mockImplementation(() => health.promise);
  const initialize = t.mock.method(runtime, '_initUserSession', async () => {});
  const start = t.mock.method(runtime, 'startHeartbeat', () => {});
  const active = new Lifecycle();
  const first = runtime.connectAll(() => !active.signal.aborted);
  const second = runtime.connectAll(() => !active.signal.aborted);
  assert.equal(first, second);
  active.dispose();
  health.resolve(new Response('{"status":"ok"}'));
  assert.equal(await first, false);
  assert.equal(initialize.mock.callCount(), 0);
  assert.equal(start.mock.callCount(), 0);
  assert.equal(globalThis.fetch.mock.callCount(), 1);
  globalThis.fetch.mock.mockImplementation(async () => new Response('{"status":"ok"}'));
  assert.equal(await runtime.connectAll(), true);
  assert.equal(start.mock.callCount(), 1);
});

test('heartbeat starts once, then stops without a stale callback issuing reminder checks', async (t) => {
  const runtime = new RuntimeService();
  const intervals = new Map();
  let next = 0;
  t.mock.method(globalThis, 'setInterval', (fn) => { intervals.set(++next, fn); return next; });
  t.mock.method(globalThis, 'clearInterval', (id) => intervals.delete(id));
  const seed = t.mock.method(runtime, 'seedExistingReminders', () => {});
  const due = t.mock.method(runtime, 'checkDueReminders', () => {});
  const calendar = t.mock.method(runtime, 'checkDueAdvanceCalendarNotifications', () => {});
  const health = deferred();
  globalThis.fetch.mock.mockImplementation(() => health.promise);
  runtime.startHeartbeat();
  runtime.startHeartbeat();
  assert.equal(intervals.size, 1);
  assert.equal(seed.mock.callCount(), 1);
  const oldTick = intervals.get(1)();
  runtime.stopHeartbeat();
  assert.equal(intervals.size, 0);
  health.resolve(new Response('{"status":"ok"}'));
  await oldTick;
  assert.equal(due.mock.callCount(), 0);
  assert.equal(calendar.mock.callCount(), 0);
  runtime.startHeartbeat();
  assert.equal(intervals.size, 1);
  runtime.stopHeartbeat();
});

test('greeting and drawer requests may finish after disconnect without updating detached UI', async (t) => {
  const lifecycle = new Lifecycle();
  const greeting = deferred();
  const notifications = deferred();
  const addMitraMessage = t.mock.fn();
  const renderList = t.mock.fn();
  t.mock.method(contextStore, 'getUserId', () => 'fixture-lifecycle-user');
  globalThis.fetch.mock.mockImplementation((url) => url.includes('/greeting/') ? greeting.promise : notifications.promise);
  const pendingGreeting = ConversationPanel.prototype.fetchDynamicGreeting.call({
    lifecycle, contextStore, addMitraMessage,
  });
  const drawer = { lifecycle, renderList, notifications: [] };
  const pendingDrawer = NotificationDrawer.prototype.fetchNotifications.call(drawer);
  lifecycle.dispose();
  greeting.resolve(new Response('{"greeting":"Delayed synthetic greeting"}'));
  notifications.resolve(new Response('{"notifications":[{"id":"fixture-notice","message":"Synthetic"}]}'));
  await Promise.all([pendingGreeting, pendingDrawer]);
  assert.equal(addMitraMessage.mock.callCount(), 0);
  assert.equal(renderList.mock.callCount(), 0);
  assert.deepEqual(drawer.notifications, []);
});

test('notifications and capability results produce one toast apiece after remount', () => {
  const bus = new EventBus();
  globalThis.document = {
    createElement: () => ({
      classList: classList(), children: [],
      appendChild(node) { this.children.push(node); },
    }),
  };
  const old = new Lifecycle();
  const oldCenter = new NotificationCenter(old.bus(bus), old);
  old.dispose();

  const current = new Lifecycle();
  const nextCenter = new NotificationCenter(current.bus(bus), current);
  bus.emit('notification.received', { text: 'Synthetic notice' });
  bus.emit('capability.completed', { capability: 'fixture' });
  assert.equal(oldCenter.element.children.length, 0);
  assert.equal(nextCenter.element.children.length, 2);
  assert.equal(bus.listeners['notification.received'].length, 1);
  assert.equal(bus.listeners['capability.completed'].length, 1);
  current.dispose();
  delete globalThis.document;
});

test('Escape closes the active capability picker and restores focus only for a live instance', () => {
  const root = { activeElement: null, querySelector: () => trigger };
  function button(id) {
    return Object.assign(new EventTarget(), { id, focus() { root.activeElement = this; } });
  }
  const trigger = button('btn-open-launcher');
  const close = button('btn-close-launcher');
  globalThis.document = {
    createElement: () => Object.assign(new EventTarget(), {
      style: {}, classList: classList(), getRootNode: () => root,
      querySelector: () => close, querySelectorAll: () => [],
      contains: (node) => node === close,
    }),
  };
  function escape() {
    const event = new Event('keydown');
    Object.defineProperty(event, 'key', { value: 'Escape' });
    window.dispatchEvent(event);
  }
  const first = new Lifecycle();
  const old = new CapabilityLauncher(null, null, first.signal);
  trigger.focus();
  old.open();
  first.dispose();
  const next = new Lifecycle();
  const fresh = new CapabilityLauncher(null, null, next.signal);
  trigger.focus();
  fresh.open();
  assert.equal(root.activeElement, close);
  escape();
  assert.equal(fresh.isOpen(), false);
  assert.equal(root.activeElement, trigger);
  assert.equal(old.isOpen(), true);
  next.dispose();
  delete globalThis.document;
});
