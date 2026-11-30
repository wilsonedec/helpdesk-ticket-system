# Technical requirements: where each one is met

This page answers the "Technical Requirements and Criteria" of the course, one by one. It says how each requirement is met, where to look,
and how it was checked.

## Minimum criteria

| # | Requirement | How the project meets it | Where to look |
| --- | --- | --- | --- |
| 1 | At least three distinct data structures, actively used in the core logic (not merely declared) | **Min-heap**: the line of waiting tickets, so the next ticket is always the root. **Hash table**: tickets by ID, accounts by username and by email, the faculty roster by employee ID, the waiting codes, failed logins, rate limits. **Stack**: Undo, and a second stack for Redo. **Doubly linked list**: the newest events of Recent activity. All four are written by us, and the program really depends on them. | `backend/data_structures/`, and where they are used: `backend/services/tickets/store.py`, `tickets/history.py`, `audit_trail.py`, `accounts/core.py`, `accounts/roster.py` |
| 2 | At least two non-trivial algorithms | **Priority scheduling** with heap sift-up and sift-down. **Merge sort** for the lists, the exports, the roster and the dashboard. **Knuth-Morris-Pratt** pattern matching for the keyword search. **djb2 hashing** with resize and rehash. None of them comes from a library. | `backend/algorithms/`, `backend/data_structures/min_heap.py`, `hash_table.py` |
| 3 | Time and space complexity analysis for all key operations and algorithms | A full table for every structure, every algorithm and every operation of the system, with the reason for each line, plus measured times. | [complexity-analysis.md](complexity-analysis.md) |
| 4 | Realistic data volumes (at least 500 to 1,000 records) with acceptable performance | Tools > "Load 1,000 sample tickets" fills the system with realistic tickets, and Tools > "Run performance test" measures the structures on 1,000, 5,000 and 10,000 tickets. Through the web routes, every request takes under 10 ms with 1,000 tickets and under 50 ms with 5,000 tickets (see the table in the complexity analysis). Every list is paged. | `backend/tools/`, the Tools page, [complexity-analysis.md](complexity-analysis.md) |
| 5 | Modular, well-commented code with consistent naming | Folders by job, one job for each file, and no file is a "do everything" file (see [code-guide.md](code-guide.md)). Every file starts with a comment that says what it is for, and every class and long function has a docstring. Python uses `snake_case`, JavaScript uses `camelCase`, and frontend file names use `kebab-case`. A linter finds no unused or undefined names, and a test guards the browser scripts against clashing names. | The folder map in the [README](../README.md), and [code-guide.md](code-guide.md) |
| 6 | A functional user interface (CLI, desktop GUI or web-based) | A web app: HTML, CSS and JavaScript in the browser, talking to the Python (Flask) backend. It works on a computer, a tablet and a phone, in light and dark mode. | `frontend/` |
| 7 | Unit or integration tests covering the critical paths | More than 270 automatic tests: every data structure and algorithm, the ticket rules (add, process, hand over, undo, redo), the accounts, sign-up and approval, the roster and its CSV import, the emailed codes, the audit trail, the CSV and PDF reports, the web routes with their roles, and the wiring of the browser scripts. | `tests/` (run `run_tests.bat`) |

## How it was checked

- **Structures and algorithms used for real.** Searching the code for where each one is created shows the heap and the hash table in `tickets/store.py`,
  the stack in `tickets/history.py`, the linked list in `audit_trail.py`, more hash tables in the accounts, the roster and the codes,
  merge sort in `tickets/queries.py`, `accounts/roster.py` and the dashboard, and KMP in the search of `tickets/queries.py`.
- **Volume and speed.** The system was loaded with 1,000 and then 5,000 tickets, and each request was timed through the web routes
  (see the complexity analysis).
- **Tests.** `run_tests.bat` runs all the tests. `OK` at the end means every one passed.
- **Code quality.** `pyflakes backend database` reports nothing, and no function in the backend is longer than about 60 lines.

## Recommended technology stack

| Item | Status |
| --- | --- |
| Language | Python |
| Version control | Git and GitHub. See [guide-github.md](guide-github.md) for the steps. |
| Persistence | SQLite (`database/`) |
| Web framework | Flask |
| Libraries only for UI and I/O | Yes. The only library to install is Flask. Python's standard library is used for SQLite, CSV files, password hashing (`hashlib`) and email (`smtplib`). The heap, hash table, stack, linked list, merge sort, KMP and the PDF writer are our own code. |

## Extra features (beyond the criteria)

- Three roles (administrator, IT staff, faculty), and each one sees and can do only its own things.
- A faculty roster (employee ID, first name, last name): only people the administrator added can ask for an account, and the administrator approves each one.
- Create account (type the employee ID and the name fills in, and can be fixed) and Forgot password, with a 6 digit code sent by Gmail in a tidy email (codes expire, work once, and are limited).
- Audit trail of every login, account change and ticket action, with CSV and PDF export.
- Undo and Redo, and a recorded handover when another IT staff member takes over a ticket.
- A bell with the newest 15 notifications, like Facebook: clicking the bell marks them all as read.
- Pictures on tickets and profiles, notes, search by ID or keyword, filters, live updates.
- Passwords stored as salted PBKDF2 hashes (nobody can read them, including the administrator), login lockout, rate limits, a check header against forged requests.
- Online hosting (PythonAnywhere), with the data kept outside the code so an update never touches it.
- A 3D animated login page, dark mode, and phone layouts.
