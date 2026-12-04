import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import axios from 'axios';
import ts from 'typescript';

const oldToken = 'synthetic-old-uniguru';
const newToken = 'synthetic-new-uniguru';
const mitraToken = 'synthetic-mitra';
const password = 'synthetic-password';
const source = readFileSync(new URL('../src/helpers/api-communicator.tsx', import.meta.url), 'utf8');
const { outputText } = ts.transpileModule(source.replaceAll('import.meta.env', '{}'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true },
});

function fixture(t, initialToken = oldToken) {
  const values = new Map([['mitra_token', mitraToken]]);
  if (initialToken) values.set('token', initialToken);
  const storage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  };
  const window = { location: { hostname: 'localhost', pathname: '/login' } };
  t.mock.method(console, 'log', () => {});
  const errors = t.mock.method(console, 'error', () => {});
  const requests = [];
  const next = new Map();
  const client = axios.create({
    adapter: async (config) => {
      requests.push({ path: config.url, authorization: config.headers.get('Authorization') });
      const result = next.get(config.url) ?? { status: 200, data: {} };
      const response = { ...result, config, headers: {}, statusText: '' };
      if (result.status >= 400 || result.networkError) {
        throw new axios.AxiosError('Synthetic failure', 'ERR_TEST', config, null,
          result.networkError ? undefined : response);
      }
      return response;
    },
  });
  Object.assign(client, { isAxiosError: axios.isAxiosError });
  const api = {};
  new Function('exports', 'require', 'localStorage', 'window', outputText)(api, () => client, storage, window);
  return { api, client, errors, next, requests, values };
}

test('login, logout and auth status clear both token and default Authorization', async (t) => {
  const { api, client, next, requests, values } = fixture(t);
  next.set('/user/login', { status: 200, data: { token: newToken } });
  await api.loginUser('fixture@example.test', password);
  await api.logoutUser();
  await api.checkAuthStatus();
  assert.deepEqual(requests.map(({ path, authorization }) => [path, authorization]), [
    ['/user/login', 'Bearer ' + oldToken],
    ['/user/logout', 'Bearer ' + newToken],
    ['/user/auth-status', undefined],
  ]);
  assert.equal(client.defaults.headers.common.Authorization, undefined);
  assert.equal(values.has('token'), false);
  assert.equal(values.get('mitra_token'), mitraToken);

  next.set('/user/login', { status: 200, data: { token: oldToken } });
  await api.loginUser('fixture@example.test', password);
  await api.checkAuthStatus();
  assert.equal(requests.at(-2).authorization, undefined);
  assert.equal(requests.at(-1).authorization, 'Bearer ' + oldToken);
});

test('logout network failure still clears local UniGuru authorization', async (t) => {
  const { api, client, next, requests, values } = fixture(t);
  next.set('/user/logout', { networkError: true });
  await assert.rejects(api.logoutUser(), { code: 'ERR_TEST' });
  await api.checkAuthStatus();
  assert.equal(requests.at(-1).authorization, undefined);
  assert.equal(client.defaults.headers.common.Authorization, undefined);
  assert.equal(values.has('token'), false);
  assert.equal(values.get('mitra_token'), mitraToken);
});

test('expired session clears the header and a subsequent login uses the new token', async (t) => {
  const { api, client, next, requests, values } = fixture(t);
  next.set('/user/auth-status', { status: 401, data: {} });
  assert.equal(await api.checkAuthStatus(), null);
  assert.equal(client.defaults.headers.common.Authorization, undefined);
  assert.equal(values.has('token'), false);
  next.set('/user/login', { status: 200, data: { token: newToken } });
  next.delete('/user/auth-status');
  await api.loginUser('fixture@example.test', password);
  await api.checkAuthStatus();
  assert.equal(requests.at(-2).authorization, undefined);
  assert.equal(requests.at(-1).authorization, 'Bearer ' + newToken);
  assert.equal(values.get('mitra_token'), mitraToken);
});

test('repeated logout and auth status without a token send no Authorization', async (t) => {
  const { api, requests, values } = fixture(t, null);
  await api.logoutUser();
  await api.logoutUser();
  await api.checkAuthStatus();
  assert.ok(requests.every(({ authorization }) => authorization === undefined));
  assert.equal(values.get('mitra_token'), mitraToken);
});

test('auth diagnostics omit request details and response payloads with synthetic credentials', async (t) => {
  const { api, errors, next } = fixture(t);
  next.set('/user/auth-status', { status: 500, data: { token: oldToken } });
  next.set('/user/signup', { status: 400, data: { password } });
  next.set('/user/logout', { networkError: true });
  await assert.rejects(api.checkAuthStatus());
  await assert.rejects(api.signupUser('Fixture', 'fixture@example.test', password));
  await assert.rejects(api.logoutUser());
  assert.ok(errors.mock.callCount() > 0);
  for (const { arguments: args } of errors.mock.calls) {
    assert.ok(args.every((value) => value == null || ['string', 'number'].includes(typeof value)), 'An auth diagnostic logged an object');
    assert.ok(!args.some((value) => String(value).includes(oldToken) || String(value).includes(password)), 'An auth diagnostic logged a synthetic credential');
  }
});
