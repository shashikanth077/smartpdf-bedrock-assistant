// Follow the OS colour scheme (Bootstrap 5.3 colour modes). Loaded before the app to avoid a flash.
(function () {
  var m = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)");
  var set = function () {
    document.documentElement.setAttribute("data-bs-theme", m && m.matches ? "dark" : "light");
  };
  set();
  if (m && m.addEventListener) m.addEventListener("change", set);
})();
