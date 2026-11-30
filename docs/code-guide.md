# Code guide

This guide is for the people who will read or change the code. It explains how the code is organized, the rules we follow, and how to add things.

## 1. The layers

A request always travels in the same direction, and every layer knows only the one below it:

```
browser (frontend/js)  ->  route (backend/routes)  ->  service (backend/services)  ->  database (database/)
                                                              |
                                                     data structures and algorithms
                                                     (backend/data_structures, backend/algorithms)
```

| Layer | Folder | Its one job | It must not |
| --- | --- | --- | --- |
| Browser | `frontend/` | Show things and send what the person did | Hold rules that matter for safety (the server checks everything again) |
| Route | `backend/routes/` | Read the request, call one service method, send the answer as JSON | Contain rules, or touch the database |
| Service | `backend/services/` | The rules of the system | Know about the web (no Flask here) |
| Data structures and algorithms | `backend/data_structures/`, `backend/algorithms/` | Our own heap, hash table, stack, linked list, merge sort and KMP | Know about tickets or accounts |
| Database | `database/` | Save and load rows (SQLite) | Contain rules |

Errors go the other way: a service raises a `ServiceError` (see `backend/errors.py`) and the web layer turns it into a message and a status code.

## 2. Where each part lives

**Tickets** (`backend/services/tickets/`): `service.py` has the actions (add, process, resolve, hand over, notes, pictures). `store.py` keeps the heap and the hash table in step with the database. `history.py` is Undo and Redo. `queries.py` only reads. `rules.py` checks what a person typed.

**Accounts** (`backend/services/accounts/`): one file for each job. `service.py` only puts the parts together.

| File | Job |
| --- | --- |
| `core.py` | The shared data (hash tables of accounts) and the checks every action needs |
| `lifecycle.py` | The first administrator, IT staff, switching an account on or off |
| `signup.py` | A faculty member asks for an account, and the administrator approves or rejects it |
| `login.py` | Logging in and out, and the lockout |
| `credentials.py` | Passwords and email addresses |
| `profile.py` | A person's own name and picture |
| `roster_admin.py` | The roster as the administrator sees it |
| `roster.py` | The roster itself: the list, the rules, the CSV import |
| `names.py` | First name, last name and the full name |
| `recovery.py`, `codes.py` | Create account and Forgot password, and the 6 digit codes |

**Emails:** `emails.py` writes them (the words and the look), `mailer.py` sends them (Gmail).

**Routes** (`backend/routes/`): `auth_routes.py`, `ticket_routes.py` and `admin_routes.py` are split into small groups of routes. `helpers.py` has what they share, and `guards.py` says who may do what.

**Browser** (`frontend/js/app/`): one folder for each part of the page. In each, `render-*.js` draws, `actions-*.js` does what the buttons do, and `*-form.js` handles the pop-up forms. Every button has a `data-action` value, and `core/actions.js` has one table that says what each value does.

## 3. Rules we follow

**Naming.** Python: `snake_case` for functions and files, `CapitalWords` for classes, `UPPER_CASE` for constants, and a leading `_` for things that are private to a file or class.
JavaScript: `camelCase` for functions, `UPPER_CASE` for constants. File names in `frontend/` use `kebab-case`. A database column is `snake_case`.

**Comments.** Every file starts with a comment that says what it is for. Every class and every function longer than a few lines has a docstring of one or two sentences.
A comment explains why, not what the next line does. Everything is written in English.

**Size.** A function should do one thing and fit on a screen (about 40 lines, and never much more than 60). A file should hold one job. When a file or function grows past that, split it into named steps.
A class that does many jobs (like the accounts service) is split into small files, one for each job.

**No copy and paste.** If two places need the same code, it goes in a shared helper (for example `backend/routes/helpers.py`).

**Tests.** A rule goes with a test. Run `run_tests.bat` before every commit.

## 4. How to add things

**A button on a page.**
1. Add the button with `data-action="my-action"` in the HTML, or in the `render-*.js` that draws it.
2. Write the function in the `actions-*.js` of that part.
3. Add one line to the `ACTIONS` table in `frontend/js/app/core/actions.js`.

The test `tests/test_frontend_wiring.py` fails if a button has no handler, or if two scripts define the same global name.

**A route.** Add it to the right group in `backend/routes/*_routes.py`. It reads the request with `json_body()`, calls one service method, and returns `jsonify(...)`. Put the rule in the service, not in the route.

**A field in the roster or in an account.**
1. Add the column to the table in `database/schema.py`, and also to `ADDED_COLUMNS` so that an older database gets it by itself when it starts.
2. Add it to the insert and update in the matching file of `database/`.
3. Add its check in `roster.py` (`clean_person`) or in the accounts `core.py`.
4. Show it in the page, and add tests.

**An email.** Add a function to `backend/services/emails.py` that returns `(subject, text, html)`, and send it with `mailer.send(to, subject, text, html)`.

## 5. Tests

`run_tests.bat` runs everything. The tests are in `tests/`:

| File | What it covers |
| --- | --- |
| `test_structures.py`, `test_algorithms.py` | The data structures and the algorithms, on their own |
| `test_ticket_service.py` | The ticket rules |
| `test_account_service.py` | Accounts, sign-up and approval, the roster, login |
| `test_recovery.py` | The codes, the email wording, the names |
| `test_api.py` | The web routes, with roles |
| `test_pictures_and_reports.py` | Pictures, CSV and PDF |
| `test_hosting.py` | The settings for the web host |
| `test_frontend_wiring.py` | The browser scripts: no name clashes, every button has a handler |

## 6. Security notes

- Passwords are salted PBKDF2 hashes. Nobody can read one.
- Every change (POST, PUT, DELETE) needs the header `X-Requested-With: fetch`, so a form on another website cannot make changes.
- Sessions use `HttpOnly` and `SameSite=Lax` cookies (and `Secure` on the web host).
- Logins, codes and employee ID checks are rate limited.
- Uploaded pictures are only saved if they really are JPG, PNG or WebP, under random names.
- Pages and data are never cached, so the Back button cannot show the app after a logout.
