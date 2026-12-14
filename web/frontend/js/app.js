// Liza on the web. Opens on "Who's learning today?", as asked: there is no
// sign-in, and the device's own picker is the front door.

import { fitStage, stage } from "./ui.js";
import { speaker } from "./voice.js";
import { go, register } from "./nav.js";
import { forgetLastProfile, lastProfile, loadProfiles, setProfile } from "./state.js";
import * as profiles from "./screens/profiles.js";
import * as signin from "./screens/signin.js";
import * as account from "./account.js";
import * as home from "./screens/home.js";
import * as kg from "./screens/kg.js";
import * as workbook from "./screens/workbook.js";
import * as dash from "./screens/dashboard.js";
import * as little from "./screens/trace.js";
import * as hubs from "./screens/hubs.js";
import * as explore from "./screens/explore.js";
import * as games from "./screens/games.js";
import * as room from "./screens/room.js";
import * as timelimit from "./timelimit.js";

register("signin", signin.signin);
register("phone", signin.phone);
register("google", signin.google);
register("picker", profiles.picker);
register("setup", profiles.setup);
register("progress", profiles.progress);
register("dashboard", dash.dashboard);
register("home", home.render);
register("kg", kg.home);
register("kg-alphabet", kg.alphabet);
register("kg-numbers", kg.numbers);
register("kg-order", kg.order);
register("kg-spell", kg.spell);
register("kg-stories", kg.stories);
register("kg-story-list", kg.storyList);
register("kg-story", kg.story);
register("kg-test", kg.test);
register("workbook", workbook.cover);
register("wb-page", workbook.page);
register("trace", little.trace);
register("path", little.path);
register("offline", little.offline);
register("games", hubs.play);
register("play", hubs.play);
register("levels", hubs.levels);
register("make", ({ topic } = {}) => (topic ? games.makeGame(topic) : games.makeScreen()));
register("quiz", hubs.quiz);
register("learn", hubs.learn);
register("me", hubs.me);
register("stickers", hubs.stickers);
register("room", room.room);
register("chapters", explore.chapters);
register("explore", explore.explore);

fitStage();
window.addEventListener("resize", fitStage);
// The first tap anywhere is what lets the page make sound.
stage.addEventListener("pointerdown", () => speaker.unlock(), { capture: true });
timelimit.start(stage);

// A link straight to a screen, for showing one part at a demo:
//   #open=home&profile=demo-6     #open=kg&profile=demo-kg
//   #open=workbook&profile=demo-kg     #open=wb-page&key=colour&profile=demo-kg
async function openFromLink() {
  const params = new URLSearchParams(location.hash.slice(1));
  const screen = params.get("open");
  if (!screen) return false;
  const profiles = await loadProfiles().catch(() => []);
  const profile = profiles.find((p) => p.id === params.get("profile"));
  if (!profile) return false;
  setProfile(profile);
  const args = Object.fromEntries(params.entries());
  delete args.open;
  delete args.profile;
  if (args.index) args.index = Number(args.index);
  go(screen, args);
  return true;
}

// Signed in: on to the students; otherwise the front door -- unless there is
// no internet, when the last student gets what still works (trace.js offline).
window.addEventListener("liza:signed-out", () => { forgetLastProfile(); go("signin"); });
const BASE = (window.LIZA_CONFIG && window.LIZA_CONFIG.apiBase || "").replace(/\/$/, "");
const reachable = () => fetch(`${BASE}/api/health`, { cache: "no-store" }).then((r) => r.ok, () => false);
account.ready.then(async () => {
  if (!account.user()) {
    if (!(await reachable()) && lastProfile()) {
      setProfile(lastProfile());
      return go("offline");
    }
    return go("signin");
  }
  openFromLink().then((opened) => { if (!opened) go("picker"); });
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js").then(() => navigator.serviceWorker.ready).then((reg) => {
    const loaded = performance.getEntriesByType("resource").map((e) => e.name);
    reg.active.postMessage({ cache: [location.href.split("#")[0], ...loaded,
      "data/kg.json", "data/trace/en.json", "data/trace/en.png", "data/trace/num.json",
      "data/trace/num.png", "data/trace/rules.json"] });
  }).catch(() => {});
}
