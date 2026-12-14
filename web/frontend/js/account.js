// Accounts: the same as Liza on the Pi -- a phone number (SMS code through
// Tekurious, backend/phone_auth.py) or a Google account (backend/google_signin.py).
// The session token is kept in memory only; the server keeps an httpOnly
// cookie, so a reload signs back in through /api/<kind>/refresh.

const BASE = (window.LIZA_CONFIG && window.LIZA_CONFIG.apiBase || "").replace(/\/$/, "");
let session = null;   // { kind: "phone" | "google", token, label }

async function post(path, body) {
  const response = await fetch(`${BASE}/api/${path}`, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  let data = {};
  try { data = await response.json(); } catch (_) { /* empty */ }
  if (!response.ok) throw Object.assign(new Error(data.detail || `Sign-in failed (${response.status}).`), { status: response.status });
  return data;
}

export const phoneApi = (path, body) => post(`phone/${path}`, body);

// A fresh session token from the cookie; false if there is none. Tries the
// kind in use first, then the other (on a fresh page load we do not know).
export async function renew() {
  const kinds = session && session.kind === "google" ? ["google", "phone"] : ["phone", "google"];
  for (const kind of kinds) {
    try {
      // 503 = the sign-in service did not answer this once (seen now and then):
      // ask again before treating it as signed out.
      const data = await post(`${kind}/refresh`, {}).catch(async (err) => {
        if (err.status !== 503) throw err;
        await new Promise((ok) => setTimeout(ok, 1500));
        return post(`${kind}/refresh`, {});
      });
      session = { kind, token: data.sessionToken, label: data.phone || data.label || (session && session.label) };
      return true;
    } catch (_) { /* not this kind */ }
  }
  session = null;
  return false;
}

export async function phoneVerify(reqId, otp) {
  const data = await phoneApi("verify", { reqId, otp });
  session = { kind: "phone", token: data.sessionToken, label: data.phone };
}

export async function googleSignIn(credential) {
  const data = await post("google/signin", { credential });
  session = { kind: "google", token: data.sessionToken, label: data.label };
}

export const googleClientId = () => post("google/config").then((d) => d.clientId);

// Resolves once we know whether someone is signed in on this browser.
export const ready = renew();

export const user = () => session;
export const signedIn = () => !!session;

export async function token() {
  if (!session) return null;
  return `${session.kind === "phone" ? "tk" : "gs"}:${session.token}`;
}

export async function leave() {
  const kind = session && session.kind;
  session = null;
  if (kind) await post(`${kind}/signout`, {}).catch(() => {});
}
