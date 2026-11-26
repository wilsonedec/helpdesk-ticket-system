/* Theme: light or dark. Loaded in the <head> so the right colors show up before the page paints. */
(function () {
  const KEY = "helpdesk-theme";

  function savedTheme() {
    try { return localStorage.getItem(KEY); } catch (error) { return null; }
  }

  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = savedTheme() || (prefersDark ? "dark" : "light");

  /* Switching colors on every element at once is slow. Instead the browser takes a picture of the old page and of the
     new page, and the new one grows out of the button as a circle (the View Transitions feature, in css/base.css).
     An older browser, or someone who asked for less motion, just gets the instant switch. */
  window.toggleTheme = function (event) {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    const apply = () => {
      root.dataset.theme = next;
      try { localStorage.setItem(KEY, next); } catch (error) { /* private mode: the choice just is not remembered */ }
    };
    const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.startViewTransition || calm) { apply(); return; }

    const button = event && event.target && event.target.closest ? event.target.closest("[data-theme-toggle]") : null;
    const box = button ? button.getBoundingClientRect() : null;
    const x = box ? box.left + box.width / 2 : window.innerWidth / 2;
    const y = box ? box.top + box.height / 2 : window.innerHeight / 2;
    const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));

    const transition = document.startViewTransition(apply);
    transition.ready.then(() => {
      root.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 750, easing: "cubic-bezier(0.22, 0.61, 0.36, 1)", pseudoElement: "::view-transition-new(root)" }
      );
    }).catch(() => { /* the theme is already switched */ });
  };

  /* Any button with data-theme-toggle switches the theme. */
  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-theme-toggle]")) window.toggleTheme(event);
  });
})();
