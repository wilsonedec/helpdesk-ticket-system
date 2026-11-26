"use strict";

/* Makes the login pages feel 3D.
   The card tilts toward the mouse, with a soft shine that follows it, and the floating tickets on the left move the
   other way, so they seem to float in front of the wall. The movement is done by CSS (css/auth.css).
   This file only tells the CSS where the mouse is: --mx and --my go from -1 (left, top) to 1 (right, bottom).
   Phones and anyone who asked for less motion just get the slow floating animation. */
(function () {
  const hasMouse = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!hasMouse || calm) return;

  const page = document.body;
  const card = document.querySelector(".auth-tilt");
  let waiting = false;
  let mouse = { x: 0, y: 0, shineX: 50, shineY: 0 };

  function apply() {
    waiting = false;
    page.style.setProperty("--mx", mouse.x.toFixed(3));
    page.style.setProperty("--my", mouse.y.toFixed(3));
    if (card) {
      card.style.setProperty("--shine-x", mouse.shineX.toFixed(1) + "%");
      card.style.setProperty("--shine-y", mouse.shineY.toFixed(1) + "%");
    }
  }

  window.addEventListener("pointermove", (event) => {
    mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
    mouse.y = (event.clientY / window.innerHeight) * 2 - 1;
    if (card) {
      const box = card.getBoundingClientRect();
      mouse.shineX = ((event.clientX - box.left) / box.width) * 100;
      mouse.shineY = ((event.clientY - box.top) / box.height) * 100;
    }
    if (!waiting) { waiting = true; requestAnimationFrame(apply); }      // at most once for every screen refresh
  });

  document.documentElement.addEventListener("mouseleave", () => {          // the mouse left the window: settle back
    mouse = { x: 0, y: 0, shineX: 50, shineY: 0 };
    apply();
  });
})();
