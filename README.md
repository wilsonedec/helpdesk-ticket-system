# Helpdesk Ticket System

A web system for the IT office of CMDI. Faculty and staff send tickets about problems (a projector that does not work, no internet in a room), and the IT staff handle them in the right order: the most urgent first, and the oldest first among equals. It is the semestral output for Data Structures and Algorithms. The heap, hash table, stack, linked list, merge sort and keyword search are written by us (see "Data structures and algorithms").

The technical requirements of the course are answered one by one in [docs/requirements-checklist.md](docs/requirements-checklist.md), and the complexity analysis is in [docs/complexity-analysis.md](docs/complexity-analysis.md). The people who will read or change the code should start with [docs/code-guide.md](docs/code-guide.md), and the administrator with [docs/guide-admin.md](docs/guide-admin.md).

## Run it on your own computer

You need Python 3.10 or newer. Double-click **`run.bat`**. The first time, it installs Flask for you. Then the browser opens at http://127.0.0.1:5000. `run_tests.bat` runs all the automatic tests.

The same thing by hand, in the project folder:

```
python -m pip install -r requirements.txt
python -B -m backend.main
```

The first time, the page asks you to set up the administrator account. Everything is saved in `database/helpdesk.db` and the pictures in `database/uploads/`. To start again from nothing, close the program and delete those two. Forgot the administrator password? Run `python -m backend.tools.reset_admin`.

## Put it online (PythonAnywhere)

The full steps, for the first time and for every update, are in [docs/guide-pythonanywhere.md](docs/guide-pythonanywhere.md). In short:

1. Upload the zip to your home folder and unzip it, so the code is in `/home/markedec/HelpdeskTicketSystem`.
2. On the **Web** tab, make a web app with **Manual configuration**. Set **Source code** and **Working directory** to that folder.
3. Paste all of `pythonanywhere_wsgi.py` into the WSGI configuration file. Turn on **Force HTTPS**, and press **Reload**.
4. Open `https://markedec.pythonanywhere.com`. The first visit shows the Setup page.
5. Free accounts must press **Run until 1 month from today** once a month.

The database, the pictures, `buildings.txt` and `mail_settings.txt` live in `/home/markedec/helpdesk_data/`, outside the code, so an update never touches them. Keep the web app at one worker, because the heap and the hash tables live in memory.

## Folder map

```
HelpdeskTicketSystem/
  run.bat, run_tests.bat         double-click to start the system, or to run the tests (your own computer)
  pythonanywhere_wsgi.py         pasted into the PythonAnywhere WSGI file
  requirements.txt               the one library to install: Flask
  docs/                          the requirement checklist, the complexity analysis, the code guide and the step-by-step guides

  backend/                       the Python code (the "server")
    main.py                      starts the system on your own computer
    wsgi.py                      starts it on a web host
    settings.py                  every number and path in one place (limits, page size, file locations)
    errors.py                    the kinds of errors, and which web status each one gives
    data_structures/             min_heap.py, hash_table.py, stack.py, linked_list.py   (written by us)
    algorithms/                  merge_sort.py, kmp_search.py                           (written by us)
    services/                    the rules of the system
      tickets/                   everything about tickets
        service.py                 the actions: add, process, hand over, resolve, reopen, priority, notes, pictures
        store.py                   keeps the heap and the hash table in step with the database
        history.py                 Undo and Redo
        queries.py                 reading: search, lists, dashboard numbers, bell, hourly chart
        rules.py                   small helpers: ticket IDs, times, pages, checks on what a person typed
        buildings.py               reads buildings.txt
      accounts/                  everything about people, one file for each job
        service.py                 puts the parts below together (the only file the routes call)
        core.py                    the shared data (hash tables of accounts) and the checks every action needs
        lifecycle.py               the first administrator, IT staff, switching an account on or off
        signup.py                  a faculty member asks for an account; the administrator approves or rejects
        login.py                   logging in and out, and the lockout
        credentials.py             passwords and email addresses
        profile.py                 a person's own name and picture
        roster_admin.py            the roster as the administrator sees it
        roster.py                  the faculty roster itself: employee ID, first name, last name, CSV import
        names.py                   first name, last name and the full name
        recovery.py                Create account and Forgot password (the emailed code steps)
        codes.py                   the 6 digit codes and their limits
        passwords.py               password hashing and the password rules
        rate_limiter.py            how often something can be tried
        email_check.py             checks an email address
      audit_trail.py             the audit trail and the History of one ticket
      emails.py                  the words and the look of every email (code, request received, approved, rejected)
      mailer.py                  sends email through Gmail (reads mail_settings.txt)
      picture_store.py           saves and deletes pictures
    routes/                      the web addresses (what the browser can ask for)
      ticket_routes.py, admin_routes.py, auth_routes.py   small groups of routes for each topic
      helpers.py (what the route files share), pages.py (the HTML pages), guards.py (who may do what)
    tools/                       sample_data.py, performance_test.py, reports.py (CSV and PDF), reset_admin.py

  database/                      saving and loading (SQLite)
    schema.py                    every table and column
    connection.py                opens the database and updates old ones
    ticket_database.py, account_database.py, roster_database.py, audit_database.py, note_database.py
    sample_buildings.txt         the first list of buildings (becomes buildings.txt)
    sample_mail_settings.txt     the first mail settings (becomes mail_settings.txt)
    cmdi_faculty.csv             the CMDI faculty and staff list (employee ID, first name, last name, office)
    sample_tickets.csv           made-up tickets for testing

  frontend/                      what the browser shows
    pages/                       the HTML: app.html (the system), login.html, create-account.html,
                                 forgot-password.html, first-time-setup.html, auth-base.html (the frame of the four account pages)
    css/                         base.css (colors), app-layout.css, dashboard.css, tickets.css, admin-pages.css, dialogs.css,
                                 animations.css, responsive.css, auth.css
    js/shared/                   used by every page: api.js (talks to the backend), helpers.js, dialogs.js, icons.js, theme.js
    js/auth/                     the account pages: login-page.js, create-account-page.js, forgot-password-page.js, ...
    js/app/                      the system itself, one folder for each part
      core/                      state.js, main.js, nav.js, render.js, actions.js, init-forms.js, tilt.js
      dashboard/ tickets/ people/ tools/ audit/ profile/    render-*.js (what is shown), actions-*.js (what buttons do), *-form.js (pop-ups)
    img/                         the logo and the tab icon

  tests/                         the automatic tests (rules, web routes, and the wiring of the browser scripts)
```

How a click travels: the browser (`frontend/js`) calls `api.js`, which asks a route (`backend/routes`). The route calls one service (`backend/services`), which uses the data structures and the database, and the answer goes back as JSON. A route never has rules, and a service never knows about the web.

## Data structures and algorithms

| Structure or algorithm | File | Used for |
| --- | --- | --- |
| Min-heap, with sift-up and sift-down (priority scheduling) | `data_structures/min_heap.py` | The line of waiting tickets: most urgent first, oldest first among equals |
| Hash table (chaining, djb2, resize) | `data_structures/hash_table.py` | Tickets by ID, accounts by username, accounts by email, the roster, waiting codes, failed logins, rate limits |
| Stack | `data_structures/stack.py` | The Undo button, and a second stack for Redo |
| Doubly linked list | `data_structures/linked_list.py` | The newest events of Recent activity |
| Merge sort | `algorithms/merge_sort.py` | In progress and Resolved lists, the oldest waiting tickets, buildings, exports, the bell |
| Knuth-Morris-Pratt search | `algorithms/kmp_search.py` | The keyword search box |

The time and space of each operation, with measured times, are in [docs/complexity-analysis.md](docs/complexity-analysis.md). The Tools page also has a "Run performance test" button.

## How the ticket code is organized

An action always goes in the same order: check what the person typed (`rules.py`), change the ticket in the store (`store.py`), remember it for Undo (`history.py`), write it in the audit trail (`audit_trail.py`). `queries.py` only reads. `service.py` is the only file the routes call.

## Who can do what

| Account | How it is made | What it can do |
| --- | --- | --- |
| Administrator | The Setup page, once. There is only one. | Everything: handle tickets, manage IT staff and the roster, audit trail, tools |
| IT Staff | Added by the administrator (Users, Accounts) | See all tickets, process, resolve, reopen, assign or take over, change priority, add notes, undo and redo, export |
| Faculty | They ask for it themselves with their employee ID, but only if the administrator put them in the roster, and the administrator must approve it | Send tickets (the office comes from the roster), add a picture, follow only their own tickets |

Passwords need 8 or more characters with an uppercase letter, a lowercase letter and a number. They are saved only as a salted PBKDF2 hash. Five wrong passwords lock a username for one minute. Students do not have accounts: IT staff can log a ticket for a student with the "Reported by" box.

## Accounts, the roster and email

**Names.** Wherever a person's name is typed (the Setup page, Add IT staff, Add faculty, Edit your name) there are two boxes: **First name** and **Last name**. There is no middle initial. The full name that people see is made from the two parts, for example "Maria Santos".

**The roster.** Only people in the faculty roster can ask for an account. Each person has an **employee ID** (for example `2026-0001`), a **first name** and a **last name**, kept in separate columns. The administrator adds them on Users > Faculty roster: one by one with **Add faculty**, from a CSV file with **Import CSV**, or with **Load CMDI list**, which adds the people in `database/cmdi_faculty.csv`. The CSV needs the columns `employee_id`, `first_name` and `last_name`. The columns `building`, `position` and `email` are optional. The employee ID is also the username.

**Create account.** The person opens Create account and types their **employee ID**. The system fills in the first name and last name by itself, and the person can fix them if the administrator typed them wrong. Then they type their email and get a 6 digit code (the email greets them by name, for example "Good morning, Maria Santos."). They type the code and choose a password. If the administrator already typed an email for that person, only that email can be used. The corrected name is saved in the account and in the roster, so the administrator sees it too.

**Approval.** The new account is not active yet. It appears on Users > Faculty roster as **Waiting for approval** (and a red number shows on the Users link). The administrator presses **Approve** or **Reject**, and the person gets an email either way. Until it is approved, the person cannot log in. After that, they can log in with the employee ID or with the email. The number of waiting requests shows on the Users link and on the Faculty roster tab, and it disappears when there are none.

**Forgot password.** On the login page: type the email, get a code, choose a new password. The answer is the same for every email, so nobody can find out who has an account. IT staff need an email on their account (Users > Email) to use it.

**The codes.** A code works once, for 10 minutes. Five wrong guesses cancel it. A new code needs a one minute wait, and one email address, or one computer, can only ask a few times an hour. Only a hash of the code is kept, in memory.

**Gmail.** The codes are sent through a Gmail account. The settings are in `mail_settings.txt` (next to the database). The steps to get the Gmail App password are in [docs/guide-gmail.md](docs/guide-gmail.md). Tools > Email shows if it is ready and can send a test message. With `mode = console`, the code is printed in the server window instead (for testing).

## Other things worth knowing

- **The building list** is the text file `buildings.txt`, one building on each line ([docs/guide-buildings.md](docs/guide-buildings.md)). A building that tickets already use stays selectable even if it is removed from the file.
- **Handing a ticket over.** When an IT staff member cannot continue (an emergency), another presses **Take over**. The audit trail records "Handed over ticket" with who it came from and who took it, and the ticket's **History** shows it. Undo takes the ticket back.
- **Undo and Redo.** Undo takes the last action back, and Redo does it again. A new action ends the Redo line. Only the person who did the action, or the administrator, can undo it.
- **The bell** keeps the newest 15 notifications. A 16th pushes out the oldest one. The moment you click the bell, everything in it counts as read and the red number goes away. The notifications are never deleted when you click them. Clicking one opens its ticket.
- **Editing your name:** click your name in the sidebar. A ticket keeps the name that was shown when something happened.
- **Live updates.** The page asks the server every 8 seconds "did anything change?", and reloads at once if yes.
- **The clock.** On the web host the clock is set to Asia/Manila (`backend/wsgi.py`).
- **Sample tickets** loaded from Tools are marked, so "Delete sample tickets" removes only them.
- **Ticket numbers** are reused: if the newest ticket is taken back with Undo, the next ticket takes the same number.

## Where to look when something breaks

| Problem | Open this file |
| --- | --- |
| Colors (light or dark) | `frontend/css/base.css`, at the top |
| Sidebar, header, bell | `frontend/css/app-layout.css` |
| Number cards, banner, charts | `frontend/css/dashboard.css` |
| Ticket table, details, picture, notes, history | `frontend/css/tickets.css` |
| Users, roster, audit trail, tools | `frontend/css/admin-pages.css` |
| Pop-ups and the "done" dialog | `frontend/css/dialogs.css` |
| Animations, shadows, smooth changes | `frontend/css/animations.css` |
| Login, create account, forgot password, setup (look and phone layout) | `frontend/css/auth.css` and `frontend/pages/auth-base.html` |
| Only wrong on a phone or tablet | `frontend/css/responsive.css` |
| A button does nothing | `frontend/js/app/core/actions.js` and the `actions-*.js` of that part |
| A card or table shows the wrong thing | the `render-*.js` of that part (`frontend/js/app/...`) |
| A pop-up form does not work | the `*-form.js` or `*-forms.js` of that part |
| The bell | `frontend/js/app/profile/notifications.js` |
| Create account or Forgot password does not work | `frontend/js/auth/` and `backend/services/accounts/recovery.py` |
| A ticket rule (next ticket, handover, pictures, notes) | `backend/services/tickets/service.py` |
| Undo or Redo | `backend/services/tickets/history.py` |
| The heap, the hash table, saving a ticket change | `backend/services/tickets/store.py` |
| Search, lists, dashboard numbers | `backend/services/tickets/queries.py` |
| What a person may type | `backend/services/tickets/rules.py` |
| Accounts, sign-up and approval, login | `backend/services/accounts/` (one file for each job, see the table in docs/code-guide.md) |
| The roster | `backend/services/accounts/roster.py` |
| What an email says or looks like | `backend/services/emails.py` |
| Sending emails, the codes | `backend/services/mailer.py`, `backend/services/accounts/codes.py` |
| A web address gives the wrong answer | `backend/routes/` |
| Saving or loading | `database/` |

In the browser, press F12 and open Console: a red message names the file and the line. On the web host, open the error log on the Web tab. After changing a `.py` or `.html` file, press Reload (on your own computer, close the program and start it again). After changing `.css` or `.js`, press Ctrl+F5.

## Tests

Double-click `run_tests.bat`, or run `python -B -m unittest discover -s tests -t . -v`. They cover each data structure and algorithm, the ticket, account, roster and email-code rules, sign-up and approval, pictures, the CSV and PDF reports, the roles, the web routes, and the browser scripts (no clashing names, every button has a handler). `OK` at the end means everything passed.

## Guides

| File | What it is for |
| --- | --- |
| [docs/guide-admin.md](docs/guide-admin.md) | The administrator: setup, IT staff, the roster, approving requests, passwords |
| [docs/code-guide.md](docs/code-guide.md) | The people who change the code: layers, rules, how to add things |
| [docs/guide-pythonanywhere.md](docs/guide-pythonanywhere.md) | Putting the system online, and updating it |
| [docs/guide-gmail.md](docs/guide-gmail.md) | Setting up Gmail for the codes |
| [docs/guide-github.md](docs/guide-github.md) | Putting the project on GitHub |
| [docs/guide-buildings.md](docs/guide-buildings.md) | Editing the building list |
| [docs/requirements-checklist.md](docs/requirements-checklist.md) | The course requirements, one by one |
| [docs/complexity-analysis.md](docs/complexity-analysis.md) | Time and space complexity, with measured times |

## Declaration of AI assistance

The course guidelines require any use of generative AI to be disclosed. Fill this in before submitting:

> We used Claude (Anthropic) to help with: ______________________________.
> The parts we wrote, changed, or rewrote ourselves: ______________________________.
