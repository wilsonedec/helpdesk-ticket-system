"use strict";

/* Small helpers used by every page: formatting times, safe text, and the toast message. */

const $ = (selector) => document.querySelector(selector);

/* Stops text typed by a user (such as "<b>") from being treated as HTML. */
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/* A full-screen message that fades in (signing out, welcome back). kind: "spinner" or "check".
   Style: css/base.css */
function showScreenOverlay(title, text, kind = "spinner") {
  const el = document.createElement("div");
  el.className = "screen-overlay";
  el.setAttribute("role", "status");
  const mark = kind === "check"
    ? `<svg class="screen-check" viewBox="0 0 52 52" aria-hidden="true"><circle cx="26" cy="26" r="23"/><path d="M15 27l8 8 14-16"/></svg>`
    : `<span class="spinner" aria-hidden="true"></span>`;
  el.innerHTML = `<div class="screen-box">${mark}<strong>${esc(title)}</strong><span>${esc(text)}</span></div>`;
  document.body.appendChild(el);
  requestAnimationFrame(() => el.classList.add("show"));
  return el;
}

function esc(value) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (c) => map[c]);
}

/* "Oct 22, 9:15 AM" */
function formatTime(iso) {
  return new Date(iso).toLocaleString("en-PH", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

/* "9:15 AM" */
function formatClock(iso) {
  return new Date(iso).toLocaleTimeString("en-PH", { hour: "numeric", minute: "2-digit" });
}

/* 72 minutes becomes "1h 12m". 1500 minutes becomes "1d 1h". */
function formatWait(minutes) {
  if (minutes < 60) return `${minutes}m`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
  return `${Math.floor(minutes / 1440)}d ${Math.floor((minutes % 1440) / 60)}h`;
}

/* The colored pill that shows how long a ticket has waited. Red after an hour, amber after half an hour. */
function waitPill(minutes) {
  const color = minutes >= 60 ? "pill-red" : minutes >= 30 ? "pill-amber" : "pill-neutral";
  return `<span class="pill ${color}">${formatWait(minutes)}</span>`;
}

/* The round picture of a person: their photo if they have one, otherwise their initials. */
function avatarHtml(person, extraClass = "") {
  const photo = person.has_photo
    ? `<img src="/api/users/${encodeURIComponent(person.key)}/photo?v=${encodeURIComponent(person.photo_version)}" alt="">`
    : "";
  return `<span class="avatar ${extraClass}">${esc(initials(person.full_name))}${photo}</span>`;
}

/* Where the problem is: "IT Building, Lab 2". */
function whereText(ticket) {
  return [ticket.building, ticket.room].filter(Boolean).join(", ");
}

/* The address of a ticket's picture. The ?v= changes when the picture changes, so the browser never shows an old one. */
function ticketPictureUrl(ticket) {
  return `/api/tickets/${encodeURIComponent(ticket.id)}/picture?v=${encodeURIComponent(ticket.picture_version)}`;
}

/* The current time as the server writes it: 2026-10-24T09:30:00 (local time, no time zone). */
function localIso(date = new Date()) {
  const two = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}` +
    `T${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`;
}

/* The colored dot and the name of a priority. */
function tag(ticket) {
  return `<span class="tag" data-p="${ticket.priority}">${esc(ticket.priority_label)}</span>`;
}

function initials(name) {
  const parts = String(name).trim().split(/\s+/);
  return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

/* A short message at the bottom of the screen. */
let toastTimer = null;
function toast(message, isError = false) {
  const el = $("#toast");
  if (!el) return;
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
}
