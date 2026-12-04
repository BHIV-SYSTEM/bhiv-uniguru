import assert from 'node:assert/strict';
import { test } from 'node:test';
import { eventBus } from '../public/mitra/src/services/eventBus.js';

globalThis.localStorage = { getItem: () => null };
const { RuntimeService } = await import('../public/mitra/src/services/RuntimeService.js');

const health = (status = 'ok') => new Response(JSON.stringify({ status }));

function fixture(t) {
  const runtime = new RuntimeService();
  const events = t.mock.method(eventBus, 'emit', () => {});
  const timers = new Map();
  let id = 0;
  t.mock.method(globalThis, 'setInterval', (run) => {
    timers.set(++id, run);
    return id;
  });
  t.mock.method(globalThis, 'clearInterval', (timer) => timers.delete(timer));
  const fetch = t.mock.method(globalThis, 'fetch', async () => health());
  const initialize = t.mock.method(runtime, '_initUserSession', async () => {});
  for (const method of ['seedExistingReminders', 'checkDueReminders', 'checkDueAdvanceCalendarNotifications']) {
    t.mock.method(runtime, method, () => {});
  }
  return { runtime, events, timers, fetch, initialize };
}

function eventNames(events) {
  return events.mock.calls.map(({ arguments: [name] }) => name);
}

test('a recognised healthy response sets measured latency and emits connected', async (t) => {
  const { runtime, events, timers, initialize } = fixture(t);
  assert.equal(await runtime.connectAll(), true);
  assert.equal(runtime.status, 'Healthy');
  assert.match(runtime.latency, /^\d+ms$/);
  assert.ok(eventNames(events).includes('runtime.connected'));
  assert.equal(timers.size, 1);
  assert.equal(initialize.mock.callCount(), 1);
});

for (const [label, response, expected] of [
  ['failed HTTP', () => new Response(null, { status: 503 }), 'Disconnected'],
  ['network timeout', () => { throw new DOMException('Synthetic timeout', 'TimeoutError'); }, 'Disconnected'],
  ['connection refusal', () => { throw new TypeError('Synthetic connection refused'); }, 'Disconnected'],
  ['malformed JSON', () => new Response('<html>Fallback</html>'), 'Unknown'],
  ['unrecognised health payload', () => new Response('{}'), 'Unknown'],
  ['explicit degradation', () => health('degraded'), 'Degraded'],
]) {
  test(label + ' does not advertise readiness or fake latency', async (t) => {
    const { runtime, events, timers, fetch, initialize } = fixture(t);
    fetch.mock.mockImplementation(response);
    assert.equal(await runtime.connectAll(), false);
    assert.equal(runtime.status, expected);
    assert.equal(runtime.latency, null);
    assert.ok(!eventNames(events).includes('runtime.connected'));
    assert.equal(timers.size, 1);
    assert.equal(initialize.mock.callCount(), 0);
  });
}

test('heartbeat retries a failed startup, loses health again and recovers without duplicate session initialization', async (t) => {
  const { runtime, events, timers, fetch, initialize } = fixture(t);
  fetch.mock.mockImplementation(async () => new Response(null, { status: 503 }));
  assert.equal(await runtime.connectAll(), false);
  const [tick] = timers.values();
  fetch.mock.mockImplementation(async () => health());
  await tick();
  assert.equal(runtime.status, 'Healthy');
  assert.match(runtime.latency, /^\d+ms$/);
  assert.ok(eventNames(events).includes('runtime.recovered'));
  assert.equal(initialize.mock.callCount(), 1);
  fetch.mock.mockImplementation(async () => { throw new TypeError('Synthetic interruption'); });
  await tick();
  assert.equal(runtime.status, 'Disconnected');
  assert.equal(runtime.latency, null);
  fetch.mock.mockImplementation(async () => health());
  await tick();
  assert.equal(runtime.status, 'Healthy');
  assert.equal(initialize.mock.callCount(), 1);
});

test('repeated mounts during failure share one pending probe and one retry timer', async (t) => {
  const { runtime, fetch, timers } = fixture(t);
  fetch.mock.mockImplementation(async () => { throw new TypeError('Synthetic interruption'); });
  const first = runtime.connectAll();
  assert.equal(runtime.connectAll(), first);
  await first;
  await runtime.connectAll();
  assert.equal(fetch.mock.callCount(), 1);
  assert.equal(timers.size, 1);
  runtime.stopHeartbeat();
  await runtime.connectAll();
  assert.equal(fetch.mock.callCount(), 2);
  assert.equal(timers.size, 1);
});

test('late startup and heartbeat responses cannot overwrite a newer mount', async (t) => {
  const { runtime, events, fetch, timers, initialize } = fixture(t);
  let resolveStartup;
  fetch.mock.mockImplementation(() => new Promise((resolve) => { resolveStartup = resolve; }));
  const staleStartup = runtime.connectAll();
  runtime.stopHeartbeat();
  fetch.mock.mockImplementation(async () => health('degraded'));
  await runtime.connectAll();
  const before = events.mock.callCount();
  resolveStartup(health());
  await staleStartup;
  assert.equal(runtime.status, 'Degraded');
  assert.equal(events.mock.callCount(), before);
  assert.equal(initialize.mock.callCount(), 0);

  let resolveHeartbeat;
  fetch.mock.mockImplementation(() => new Promise((resolve) => { resolveHeartbeat = resolve; }));
  const [tick] = timers.values();
  const staleHeartbeat = tick();
  runtime.stopHeartbeat();
  fetch.mock.mockImplementation(async () => new Response(null, { status: 503 }));
  await runtime.connectAll();
  const after = events.mock.callCount();
  resolveHeartbeat(health());
  await staleHeartbeat;
  assert.equal(runtime.status, 'Disconnected');
  assert.equal(events.mock.callCount(), after);
  assert.equal(initialize.mock.callCount(), 0);
});
