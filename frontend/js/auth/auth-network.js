"use strict";

/* The moving background of the account pages: dots that drift and join with lines when they are close.
   Lines also reach out to the mouse, like a network that notices you.
   It draws on the <canvas id="network-bg"> and stops when the tab is hidden or when the person asked for less motion. */
(function () {
  const canvas = document.getElementById("network-bg");
  if (!canvas) return;
  const context = canvas.getContext("2d");
  if (!context) return;                          // a browser without canvas just has no moving background
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const LINK_DISTANCE = 130;
  const MOUSE_DISTANCE = 170;

  let width = 0;
  let height = 0;
  let dots = [];
  const mouse = { x: -1000, y: -1000 };

  function lineColor() {
    // The color of the lines follows the theme (see --net-rgb in css/auth.css).
    return getComputedStyle(document.documentElement).getPropertyValue("--net-rgb").trim() || "18,38,63";
  }

  function resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    const count = Math.round(Math.min(95, (width * height) / 14000));       // fewer dots on a small screen
    dots = Array.from({ length: count }, () => ({
      x: Math.random() * width, y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.45, vy: (Math.random() - 0.5) * 0.45,
    }));
  }

  function draw() {
    const rgb = lineColor();
    context.clearRect(0, 0, width, height);
    for (let i = 0; i < dots.length; i++) {
      const a = dots[i];
      if (!calm) {
        a.x += a.vx;
        a.y += a.vy;
        if (a.x < 0 || a.x > width) a.vx *= -1;
        if (a.y < 0 || a.y > height) a.vy *= -1;
      }
      for (let j = i + 1; j < dots.length; j++) {
        const b = dots[j];
        const gap = Math.hypot(a.x - b.x, a.y - b.y);
        if (gap < LINK_DISTANCE) {
          context.strokeStyle = `rgba(${rgb}, ${(1 - gap / LINK_DISTANCE) * 0.38})`;
          context.beginPath();
          context.moveTo(a.x, a.y);
          context.lineTo(b.x, b.y);
          context.stroke();
        }
      }
      const toMouse = Math.hypot(a.x - mouse.x, a.y - mouse.y);
      if (toMouse < MOUSE_DISTANCE) {
        context.strokeStyle = `rgba(18, 201, 176, ${(1 - toMouse / MOUSE_DISTANCE) * 0.7})`;
        context.beginPath();
        context.moveTo(a.x, a.y);
        context.lineTo(mouse.x, mouse.y);
        context.stroke();
        if (!calm) { a.x += (mouse.x - a.x) * 0.002; a.y += (mouse.y - a.y) * 0.002; }     // the dots lean toward the mouse
      }
      context.fillStyle = `rgba(${rgb}, 0.6)`;
      context.beginPath();
      context.arc(a.x, a.y, 2.2, 0, Math.PI * 2);
      context.fill();
    }
    if (!calm && !document.hidden) requestAnimationFrame(draw);
  }

  window.addEventListener("pointermove", (event) => { mouse.x = event.clientX; mouse.y = event.clientY; });
  window.addEventListener("resize", () => { resize(); if (calm) draw(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !calm) requestAnimationFrame(draw); });
  resize();
  draw();
})();
