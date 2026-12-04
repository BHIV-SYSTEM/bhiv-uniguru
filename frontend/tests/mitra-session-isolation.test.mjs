import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

const hostToken = 'fixture-host-credential';
const hostKeys = {
  token: hostToken,
  authToken: 'fixture-other-host-credential',
  jwt: 'fixture-other-host-jwt',
  user_id: 'fixture-host-user',
  user: JSON.stringify({ id: 'fixture-host-user' }),
  email: 'host-fixture@example.test',
};
const ownedKey = 'mitra_token';
const fixtureBase = 'https://mitra.example.test';

const parseUrl = (url) => new URL(url).pathname;
const response = (data, status = 200) => new Response(JSON.stringify(data), { status });

function fixtureToken(userId, seconds = 3600, extraClaims = {}) {
  const encode = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
  const header = encode({ alg: 'HS256', typ: 'JWT' });
  const payload = encode({ sub: userId, exp: Math.floor(Date.now() / 1000) + seconds, ...extraClaims });
  return [header, payload, 'fixture-signature'].join('.');
}

function browserStorage(values) {
  const data = new Map(Object.entries(values));
  const reads = [];
  const mutations = [];
  return {
    reads,
    mutations,
    getItem(key) {
      reads.push(key);
      return data.get(key) ?? null;
    },
    setItem(key, value) {
      mutations.push(key);
      data.set(key, String(value));
    },
    removeItem(key) {
      mutations.push(key);
      data.delete(key);
    },
  };
}

globalThis.localStorage = browserStorage({});
const { buildHeaders, controlPlane, ensureAuthToken } = await import('../public/mitra/src/services/controlPlane.js');
const { ContextStore, contextStore } = await import('../public/mitra/src/services/contextStore.js');
const { clearMitraToken, readMitraToken } = await import('../public/mitra/src/services/mitraCredentials.js');
const { RuntimeService } = await import('../public/mitra/src/services/RuntimeService.js');
const { ConversationPanel } = await import('../public/mitra/src/components/ConversationPanel.js');
const { NotificationDrawer } = await import('../public/mitra/src/components/NotificationDrawer.js');

beforeEach((t) => {
  t.mock.method(globalThis, 'fetch', async () => { throw new Error('Unexpected fixture network request'); });
  t.mock.method(console, 'log', () => {});
  globalThis.localStorage = browserStorage({
    ...hostKeys,
    mitra_context_store: JSON.stringify({
      history: [], userId: 'fixture-host-user', sessionId: 'legacy-ambiguous-session',
    }),
  });
  globalThis.window = {
    __MITRA_API_BASE_URL: fixtureBase,
    __MITRA_HOST_APP: 'uniguru',
    location: { hostname: 'fixture.example.test', pathname: '/chatpage' },
  };
  contextStore.state = contextStore.loadState();
  contextStore.explicitUserId = null;
});

function assertHostUntouched() {
  assert.ok(!localStorage.reads.some((key) => Object.hasOwn(hostKeys, key)), 'MITRA read a host key');
  assert.ok(!localStorage.mutations.some((key) => Object.hasOwn(hostKeys, key)), 'MITRA changed a host key');
  for (const [key, value] of Object.entries(hostKeys)) {
    assert.ok(localStorage.getItem(key) === value, 'Host storage changed');
  }
}

function assertBearer(headers, expected) {
  assert.ok(headers.Authorization === (expected ? 'Bearer ' + expected : undefined), 'Unexpected Bearer credential');
}

function simulateUniGuru(t, logoutSucceeds = true) {
  let interceptRequest;
  const axios = {
    defaults: { headers: { common: {} } },
    interceptors: {
      request: { use: (callback) => { interceptRequest = callback; } },
      response: { use() {} },
    },
    get: t.mock.fn(async () => {
      if (!logoutSucceeds) throw new Error('Simulated logout network error');
      return { status: 200, data: { ok: true } };
    }),
  };
  const apiSource = readFileSync(new URL('../src/helpers/api-communicator.tsx', import.meta.url), 'utf8')
    .replaceAll('import.meta.env', '{}');
  const { outputText } = ts.transpileModule(apiSource, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true },
  });
  const exports = {};
  new Function('exports', 'require', outputText)(exports, (id) => {
    assert.equal(id, 'axios');
    return axios;
  });
  return { axios, interceptRequest, logoutUser: exports.logoutUser };
}

test('A: MITRA initializes with its guest credential while a UniGuru session exists', async (t) => {
  const guest = fixtureToken('mitra-initial');
  const runtime = new RuntimeService();
  t.mock.method(runtime, 'startHeartbeat', () => {});
  const calls = [];
  globalThis.fetch.mock.mockImplementation(async (url, options) => {
    const path = parseUrl(url);
    calls.push(path);
    if (path === '/health') return response({ status: 'ok' });
    if (path === '/api/auth/guest') {
      assert.equal(options.method, 'POST');
      assert.equal(options.body, '{}');
      assertBearer(options.headers, null);
      return response({ access_token: guest, user: { id: 'mitra-initial' } });
    }
    assertBearer(options.headers, guest);
    return response({ session_id: 'mitra-new-session' });
  });
  assert.equal(await runtime.connectAll(), true);
  assert.deepEqual(calls, ['/health', '/api/auth/guest', '/api/companion/session/mitra-initial']);
  assert.equal(contextStore.getSessionId(), 'mitra-new-session');
  assertHostUntouched();
});

test('B: each MITRA 401 retry clears only the presented MITRA credential', async () => {
  const operations = [
    () => controlPlane.sendCapability('email', 'send_email', {}),
    () => controlPlane.sendCapability('whatsapp', 'send_message', {}),
    () => controlPlane.confirmCommunicationAction('fixture-action'),
  ];
  for (const action of operations) {
    const guest = fixtureToken('mitra-rejected');
    localStorage.setItem(ownedKey, guest);
    const calls = [];
    globalThis.fetch.mock.mockImplementation(async (url, options) => {
      calls.push(parseUrl(url));
      assertBearer(options.headers, calls.length === 1 ? guest : null);
      return calls.length === 1 ? response({}, 401) : response({ result: { status: 'success' } });
    });
    await action();
    assert.equal(calls.length, 2);
    assert.equal(calls[0], calls[1]);
    assert.equal(readMitraToken(), null);
  }
  assertHostUntouched();
});

test('B: a rejected previous request cannot clear a newer MITRA credential', () => {
  const previous = fixtureToken('mitra-previous');
  const current = fixtureToken('mitra-next');
  localStorage.setItem(ownedKey, current);
  clearMitraToken(previous);
  assert.ok(readMitraToken() === current, 'A stale rejection cleared the current credential');
  assertHostUntouched();
});

test('B: an auth error card redacts an echoed credential', () => {
  const guest = fixtureToken('mitra-card');
  localStorage.setItem(ownedKey, guest);
  const card = { style: {}, setAttribute() {}, querySelector: () => null };
  globalThis.document = { createElement: () => card };
  try {
    const panel = {
      element: { appendChild() {} },
      scrollToBottom() {},
      escapeHtml: ConversationPanel.prototype.escapeHtml,
    };
    ConversationPanel.prototype.addCapabilityErrorCard.call(panel, 'fixture', '401 rejected ' + guest);
    assert.ok(!card.innerHTML.includes(guest), 'Credential appeared in UI text');
    assert.match(card.innerHTML, /\[redacted\]/);
    assert.equal(readMitraToken(), null);
    assertHostUntouched();
  } finally {
    delete globalThis.document;
  }
});

test('C: chat refreshes its guest token without changing request shape', async () => {
  const initial = fixtureToken('mitra-old');
  const refreshed = fixtureToken('mitra-new');
  localStorage.setItem(ownedKey, initial);
  contextStore.setSessionId('mitra-old-session');
  const chatBodies = [];
  globalThis.fetch.mock.mockImplementation(async (url, options) => {
    if (parseUrl(url) === '/api/auth/guest') return response({ token: refreshed, user: { id: 'mitra-new' } });
    assert.equal(parseUrl(url), '/api/companion/chat');
    chatBodies.push(JSON.parse(options.body));
    assertBearer(options.headers, chatBodies.length === 1 ? initial : refreshed);
    if (chatBodies.length === 1) return response({}, 401);
    return response({ message: 'Fixture reply', session_id: 'mitra-refreshed-session' });
  });
  await controlPlane.sendMessage('What is light?');
  assert.deepEqual(chatBodies.map((body) => body.user_id), ['mitra-old', 'mitra-new']);
  assert.deepEqual(Object.keys(chatBodies[0]).sort(), Object.keys(chatBodies[1]).sort());
  assert.equal(contextStore.getSessionId(), 'mitra-refreshed-session');
  assert.ok(readMitraToken() === refreshed, 'MITRA credential did not refresh');
  assertHostUntouched();
});

for (const logoutSucceeds of [true, false]) {
  test('D: UniGuru logout isolates MITRA after ' + (logoutSucceeds ? 'success' : 'failure'), async (t) => {
    const guest = fixtureToken('mitra-logout');
    localStorage.setItem(ownedKey, guest);
    const uniGuru = simulateUniGuru(t, logoutSucceeds);
    t.mock.method(console, 'error', () => {});
    const config = uniGuru.interceptRequest({ method: 'get', headers: {} });
    assertBearer(config.headers, hostToken);
    if (logoutSucceeds) await uniGuru.logoutUser();
    else await assert.rejects(uniGuru.logoutUser(), /Simulated logout network error/);
    assert.equal(uniGuru.axios.get.mock.calls[0].arguments[0], '/user/logout');
    const headers = await buildHeaders();
    assertBearer(headers, guest);
    assert.equal(localStorage.getItem('token'), null);
    assert.ok(readMitraToken() === guest, 'Host logout removed the MITRA credential');
  });
}

test('E: reload restores only the owner-bound MITRA session and each app reads its own token', async (t) => {
  const guest = fixtureToken('mitra-reload');
  localStorage.setItem(ownedKey, guest);
  contextStore.setSessionId('mitra-bound-session');
  const previousWindow = globalThis.window;
  globalThis.window = { ...previousWindow };
  const reloaded = new ContextStore();
  assert.equal(reloaded.getUserId(), 'mitra-reload');
  assert.equal(reloaded.getSessionId(), 'mitra-bound-session');
  assertBearer(await buildHeaders(), guest);
  assertHostUntouched();
  const uniGuru = simulateUniGuru(t);
  assertBearer(uniGuru.axios.defaults.headers.common, hostToken);
  assertBearer(uniGuru.interceptRequest({ headers: {} }).headers, hostToken);
});

test('E: a late session response cannot attach to a different MITRA identity', async () => {
  localStorage.setItem(ownedKey, fixtureToken('mitra-prior'));
  let started;
  let finish;
  const requested = new Promise((resolve) => { started = resolve; });
  globalThis.fetch.mock.mockImplementation((url) => {
    assert.equal(parseUrl(url), '/api/companion/session/mitra-prior');
    return new Promise((resolve) => {
      finish = resolve;
      started();
    });
  });
  const pending = controlPlane.initSession('mitra-prior');
  await requested;
  localStorage.setItem(ownedKey, fixtureToken('mitra-current'));
  contextStore.setSessionId('mitra-current-session');
  finish(response({ session_id: 'mitra-prior-session' }));
  await pending;
  assert.equal(contextStore.getSessionId(), 'mitra-current-session');
  assertHostUntouched();
});

test('reminders, greeting, and notifications share only the MITRA credential', async () => {
  const guest = fixtureToken('mitra-direct');
  localStorage.setItem(ownedKey, guest);
  const seen = [];
  globalThis.fetch.mock.mockImplementation(async (url, options) => {
    assertBearer(options.headers, guest);
    seen.push(parseUrl(url));
    return response({});
  });
  await new RuntimeService().seedExistingReminders();
  await ConversationPanel.prototype.fetchDynamicGreeting.call({
    contextStore, addMitraMessage() {},
  });
  await NotificationDrawer.prototype.fetchNotifications.call({
    notifications: [], renderList() {},
  });
  assert.deepEqual(seen, [
    '/api/pages/reminders/list',
    '/api/companion/greeting/mitra-direct',
    '/api/v1/notifications/mitra-direct',
  ]);
  assertHostUntouched();
});

test('F: malformed and expired credentials are never sent as Bearer values', async () => {
  globalThis.fetch.mock.mockImplementation(async (url) => {
    assert.equal(parseUrl(url), '/api/auth/guest');
    return response({ access_token: 'malformed-fixture-response' });
  });
  for (const credential of [null, 'malformed-fixture-storage', fixtureToken('expired', -10)]) {
    if (credential) localStorage.setItem(ownedKey, credential);
    else localStorage.removeItem(ownedKey);
    assert.equal(contextStore.getSessionId(), null);
    assert.equal(contextStore.getUserId(), null);
    assertBearer(await buildHeaders(), null);
  }
  assert.equal(globalThis.fetch.mock.callCount(), 3);
  assertHostUntouched();
});

test('F: a guest error never logs the provider exception or a credential', async (t) => {
  const guest = fixtureToken('mitra-private-fixture');
  globalThis.fetch.mock.mockImplementation(async () => { throw new Error('Provider echoed ' + guest); });
  const warn = t.mock.method(console, 'warn', () => {});
  assert.equal(await ensureAuthToken(), null);
  assert.equal(warn.mock.callCount(), 1);
  const args = warn.mock.calls[0].arguments;
  assert.ok(args.length === 1 && typeof args[0] === 'string' && !args[0].includes(guest), 'Credential appeared in logs');
  assertHostUntouched();
});

test('G: repeated concurrent initialization shares one guest exchange', async () => {
  const guest = fixtureToken('mitra-concurrent');
  let guestRequests = 0;
  globalThis.fetch.mock.mockImplementation(async (url) => {
    if (parseUrl(url) === '/api/auth/guest') {
      guestRequests++;
      return response({ access_token: guest });
    }
    return response({ session_id: 'mitra-concurrent-session' });
  });
  const runtime = new RuntimeService();
  await Promise.all([runtime._initUserSession(), runtime._initUserSession(), runtime._initUserSession()]);
  assert.equal(guestRequests, 1);
  assert.ok(readMitraToken() === guest, 'MITRA credential was not retained');
  assertHostUntouched();
});

test('G: a guest response in flight cannot recreate the credential after MITRA logout', async () => {
  let finish;
  const guest = fixtureToken('mitra-late');
  globalThis.fetch.mock.mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  const pending = ensureAuthToken();
  clearMitraToken();
  finish(response({ access_token: guest }));
  assert.equal(await pending, null);
  assert.equal(readMitraToken(), null);
  assertHostUntouched();
});

test('MITRA source contains no direct host credential fallback', () => {
  const modules = [
    'services/controlPlane.js',
    'services/contextStore.js',
    'services/RuntimeService.js',
    'services/mitraCredentials.js',
    'components/ConversationPanel.js',
    'components/NotificationDrawer.js',
    'components/Navbar.js',
  ];
  for (const file of modules) {
    const source = readFileSync(new URL('../public/mitra/src/' + file, import.meta.url), 'utf8');
    assert.doesNotMatch(source, /localStorage\.(?:getItem|setItem|removeItem)\(['"](?:token|authToken|jwt|user_id)['"]/);
  }
});
