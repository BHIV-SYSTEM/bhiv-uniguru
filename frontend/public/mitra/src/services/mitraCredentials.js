// The standalone MITRA logout already uses this companion-owned key.
const TOKEN_KEY = 'mitra_token';
let credentialVersion = 0;

function decodeJson(segment) {
  const bytes = Uint8Array.from(
    atob(segment.replace(/-/g, '+').replace(/_/g, '/')),
    (character) => character.charCodeAt(0)
  );
  return JSON.parse(new TextDecoder().decode(bytes));
}

export function parseMitraToken(token) {
  if (typeof token !== 'string' || !/^[\w-]+\.[\w-]+\.[\w-]+$/.test(token)) return null;

  try {
    const [header, payload] = token.split('.');
    const algorithm = decodeJson(header)?.alg;
    if (typeof algorithm !== 'string' || !algorithm || algorithm.toLowerCase() === 'none') return null;

    // This is a format check. The MITRA server still validates the signature.
    const claims = decodeJson(payload);
    if (!claims || typeof claims !== 'object' || Array.isArray(claims)) return null;
    if (claims.exp !== undefined && !Number.isFinite(claims.exp)) return null;
    return claims;
  } catch {
    return null;
  }
}

export function readMitraCredential() {
  try {
    const token = localStorage.getItem(TOKEN_KEY);
    const claims = parseMitraToken(token);
    if (!claims || (claims.exp !== undefined && claims.exp * 1000 <= Date.now())) return null;
    return { token, claims };
  } catch {
    return null;
  }
}

export function readMitraToken() {
  return readMitraCredential()?.token ?? null;
}

export function getMitraCredentialVersion() {
  return credentialVersion;
}

export function storeMitraToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearMitraToken(expectedToken) {
  if (expectedToken === undefined) credentialVersion++;
  try {
    if (expectedToken !== undefined) {
      if (!expectedToken || localStorage.getItem(TOKEN_KEY) !== expectedToken) return;
      credentialVersion++;
    }
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be unavailable in restricted browser contexts.
  }
}
