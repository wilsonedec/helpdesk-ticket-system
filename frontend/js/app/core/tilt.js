"use strict";

/* A small 3D tilt: the number cards and the "Next in line" banner lean toward the mouse.
   This only sets --tilt-x and --tilt-y. The CSS (css/animations.css) does the leaning.
   It is off on phones and for anyone who asked for less motion. */
(function () {
  const hasMouse = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!hasMouse || calm) return;

  const TILTED = ".kpi, .banner";

  document.addEventListener("pointermove", (event) => {
    const el = event.target.closest ? event.target.closest(TILTED) : null;
    if (!el) return;
    const box = el.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width - 0.5;       // -0.5 (left) to 0.5 (right)
    const y = (event.clientY - box.top) / box.height - 0.5;
    el.style.setProperty("--tilt-x", (x * 9).toFixed(2) + "deg");
    el.style.setProperty("--tilt-y", (y * -7).toFixed(2) + "deg");
  });

  document.addEventListener("pointerout", (event) => {
    const el = event.target.closest ? event.target.closest(TILTED) : null;
    if (el && !el.contains(event.relatedTarget)) {
      el.style.removeProperty("--tilt-x");
      el.style.removeProperty("--tilt-y");
    }
  });
})();
