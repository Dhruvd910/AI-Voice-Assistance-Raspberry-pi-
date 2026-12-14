// Where the backend is. Empty means the same site that served this page, which
// is how it runs on the Pi (one uvicorn process serves both). On Firebase
// Hosting set it to the Cloud Run URL, e.g. "https://liza-web-xxxxx.a.run.app".
window.LIZA_CONFIG = {
  apiBase: "",
};
