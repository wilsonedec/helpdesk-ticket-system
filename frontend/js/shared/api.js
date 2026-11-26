"use strict";

/* The only file that talks to the backend. Every page uses api(), post(), postForm() or del(). */

async function api(path, options = {}) {
  const isForm = options.body instanceof FormData;           // a picture upload: the browser sets the content type itself
  const response = await fetch(path, {
    ...options,
    headers: { ...(isForm ? {} : { "Content-Type": "application/json" }), "X-Requested-With": "fetch", ...(options.headers || {}) },
  });
  let body = {};
  try { body = await response.json(); } catch (error) { /* the reply had no JSON */ }

  // Inside the app, a 401 means the login ended. Go back to the login page.
  if (response.status === 401 && window.REDIRECT_ON_401) {
    window.location.href = "/login";
    throw new Error("Please log in.");
  }
  if (!response.ok) {
    throw new Error(body.error || "Something went wrong. Try again.");
  }
  return body;
}

function post(path, data) {
  return api(path, { method: "POST", body: JSON.stringify(data || {}) });
}

function postForm(path, form) {
  return api(path, { method: "POST", body: form });
}

function del(path) {
  return api(path, { method: "DELETE" });
}
