// يعمل محلياً وعبر Cloudflare Worker (almawada.online) بنفس النطاق مباشرة،
// وإذا فُتح عبر Cloudflare Pages (*.pages.dev) يتصل بخادم Render تلقائياً.
(function () {
  var host = window.location.hostname || "";
  if (host.endsWith(".pages.dev")) {
    window.API_BASE = "https://al-mawada.onrender.com";
  } else {
    window.API_BASE = "";
  }
})();
