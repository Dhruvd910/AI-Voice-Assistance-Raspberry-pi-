// The front door, the same as Liza on the Pi and with the same accounts:
// Student or Teacher (teacher comes later), then a phone number (SMS code) or
// Google. After that, the student picker -- or, for a new account with no
// students yet, the add-a-student onboarding.

import * as account from "../account.js";
import { go } from "../nav.js";
import { at, h, stage, toast } from "../ui.js";

function frame(title, subtitle) {
  const screen = h("div", { class: "screen bg-garden wash" });
  stage.appendChild(screen);
  screen.append(at(h("div", { class: "title", text: title }), 0, 40),
    at(h("div", { class: "subtitle", text: subtitle }), 0, 82));
  return screen;
}

function bigChoice(label, sub, colour, onclick) {
  return h("button", { class: `pill-btn ${colour} big-choice`, onclick }, label, h("small", { text: sub }));
}

export function signin({ step = "role" } = {}) {
  if (step === "role") {
    const screen = frame("Welcome to Liza", "Who is signing in?");
    screen.append(
      at(bigChoice("Student", "I am here to learn", "navy", () => go("signin", { step: "method" })), 150, 150, 240, 150),
      at(bigChoice("Teacher", "Coming soon", "teal", () => go("signin", { step: "teacher" })), 410, 150, 240, 150));
  } else if (step === "teacher") {
    const screen = frame("Teacher sign-in", "Teachers can sign in soon. For now, sign in as a student.");
    screen.append(at(h("button", { class: "pill-btn white", text: "Back", onclick: () => go("signin") }), 40, 400, 184, 46));
  } else {
    const screen = frame("Student sign-in", "How do you want to sign in?");
    screen.append(
      at(bigChoice("Phone number", "We text you a code", "navy", () => go("phone")), 150, 150, 240, 150),
      at(bigChoice("Google", "Your Google account", "white", () => go("google")), 410, 150, 240, 150),
      at(h("button", { class: "pill-btn white", text: "Back", onclick: () => go("signin") }), 40, 400, 184, 46));
  }
}

// Google's own button (Google Identity Services); the server checks what it
// returns (backend/google_signin.py).
export function google() {
  const screen = frame("Student sign-in: Google", "Choose your Google account.");
  const slot = h("div", { class: "google-slot" });
  screen.append(at(slot, 200, 170, 400, 60),
    at(h("button", { class: "pill-btn white", text: "Back", onclick: () => go("signin", { step: "method" }) }), 40, 400, 184, 46));
  Promise.all([account.googleClientId(), loadGoogle()]).then(([clientId]) => {
    if (!clientId) return toast("Google sign-in is not set up yet.", 4000);
    window.google.accounts.id.initialize({
      client_id: clientId,
      callback: ({ credential }) => account.googleSignIn(credential)
        .then(() => go("picker")).catch((err) => toast(err.message, 4000)),
    });
    window.google.accounts.id.renderButton(slot, { theme: "outline", size: "large", width: 400, text: "signin_with" });
  }).catch((err) => toast(err.message || "Could not load Google sign-in.", 4000));
}

// shortcut: Tekurious is in test mode (no SMS, the code is always 123456); remove when real SMS starts.
function otpNote() {
  return h("div", { class: "auth-note", text: "Note: the OTP is 123456" });
}

let googleScript = null;
function loadGoogle() {
  googleScript = googleScript || new Promise((resolve, reject) => {
    const tag = h("script", { src: "https://accounts.google.com/gsi/client", async: true });
    tag.onload = resolve;
    tag.onerror = () => { googleScript = null; reject(new Error("Could not load Google sign-in.")); };
    document.head.appendChild(tag);
  });
  return googleScript;
}

// Phone sign-in: number -> SMS code -> in. One flow for new and returning
// parents; a new number also needs a name and the terms tick (the service
// answers "signup required" without them).
export function phone() {
  const screen = h("div", { class: "screen bg-garden wash" });
  stage.appendChild(screen);
  const title = h("div", { class: "title", text: "Student sign-in: phone" });
  const subtitle = h("div", { class: "subtitle", text: "We will send a code by SMS." });
  screen.append(at(title, 0, 40), at(subtitle, 0, 82));

  const card = h("form", { class: "auth-card" });
  const country = h("select", { "aria-label": "Country code" });
  const number = h("input", { type: "tel", placeholder: "Phone number", autocomplete: "tel-national", required: true,
    inputmode: "numeric" });
  const name = h("input", { type: "text", placeholder: "Your name (first time only)", autocomplete: "name", maxlength: "40" });
  const agree = h("input", { type: "checkbox", id: "phone-agree" });
  const agreeText = h("span");
  const send = h("button", { class: "pill-btn navy", type: "submit", text: "Send code" });
  // Under 18: the parent signs in with their own phone and gives consent
  // (the sign-in service only makes accounts for adults).
  let minor = false;
  const adultBtn = h("button", { type: "button", class: "age-btn", text: "I am 18 or older" });
  const minorBtn = h("button", { type: "button", class: "age-btn", text: "I am under 18" });
  function setAge(isMinor) {
    minor = isMinor;
    adultBtn.classList.toggle("on", !minor);
    minorBtn.classList.toggle("on", minor);
    number.placeholder = minor ? "Parent's phone number" : "Phone number";
    name.placeholder = minor ? "Parent's name (first time only)" : "Your name (first time only)";
    agreeText.textContent = minor
      ? " I am the parent or guardian. I give consent for my child to use Liza and agree to the terms and privacy policy."
      : " I am 18 or older and agree to the terms and privacy policy";
    subtitle.textContent = minor ? "Ask a parent: the code goes to their phone." : "We will send a code by SMS.";
  }
  adultBtn.onclick = () => setAge(false);
  minorBtn.onclick = () => setAge(true);
  card.append(h("div", { class: "auth-row" }, adultBtn, minorBtn), h("div", { class: "auth-row" }, country, number), name,
    h("label", { class: "auth-check", for: "phone-agree" }, agree, agreeText), otpNote(), send);
  setAge(false);
  screen.appendChild(at(card, 220, 104, 360, 320));
  account.phoneApi("countries").then(({ items }) => {
    for (const c of items) country.appendChild(h("option", { value: c.dialCode, text: `${c.flag} ${c.dialCode}` }));
  }).catch((err) => toast(err.message, 4000));

  let reqId = null, full = "", cooldown = 0;
  const code = h("input", { type: "text", placeholder: "6-digit code", autocomplete: "one-time-code", inputmode: "numeric",
    maxlength: "6", required: true });
  const enter = h("button", { class: "pill-btn navy", type: "submit", text: "Sign in" });
  const again = h("button", { class: "pill-btn white", type: "button", text: "Send the code again" });
  const codeCard = h("form", { class: "auth-card" }, code, otpNote(), enter, again);

  async function sendCode() {
    full = country.value + number.value.replace(/\D/g, "").replace(/^0+/, "");
    const body = { phone: full };
    if (name.value.trim()) Object.assign(body, { displayName: name.value.trim(), agree: agree.checked });
    ({ reqId } = await account.phoneApi("send", body));
    cooldown = 30;   // the doc asks for a resend cooldown; the server also answers 429
    const tick = setInterval(() => {
      again.disabled = --cooldown > 0;
      again.textContent = cooldown > 0 ? `Send again in ${cooldown}s` : "Send the code again";
      if (cooldown <= 0) clearInterval(tick);
    }, 1000);
    again.disabled = true;
  }

  card.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (minor && !agree.checked) return toast("Under 18: a parent must tick the consent box.", 4000);
    send.disabled = true;
    try {
      await sendCode();
      card.remove();
      subtitle.textContent = `Type the code we sent to ${full}.`;
      screen.appendChild(at(codeCard, 220, 130, 360, 220));
      setTimeout(() => code.focus(), 50);
    } catch (err) { toast(err.message, 4000); }
    send.disabled = false;
  });
  again.addEventListener("click", () => sendCode().then(() => toast("Sent again.")).catch((err) => toast(err.message, 4000)));
  codeCard.addEventListener("submit", async (e) => {
    e.preventDefault();
    enter.disabled = true;
    try {
      await account.phoneVerify(reqId, code.value);
      go("picker");
    } catch (err) {
      // A new number sent without name + tick: start again from the number.
      if (err.status === 403 && !/guardian/i.test(err.message)) {
        toast("New here? Add your name and tick the box, then send the code again.", 5000);
        codeCard.remove();
        screen.appendChild(card);
      } else toast(err.message, 4000);
      enter.disabled = false;
    }
  });

  screen.appendChild(at(h("button", { class: "pill-btn white", text: "Back", onclick: () => go("signin", { step: "method" }) }),
    40, 420, 160, 44));
  setTimeout(() => number.focus(), 50);
}
