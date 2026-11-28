# Technical requirements: where each one is met

This page answers the "Technical Requirements and Criteria" of the course, one by one, and says where to look.

## Minimum criteria

| # | Requirement | How the project meets it | Where to look |
| --- | --- | --- | --- |
| 1 | At least three distinct data structures, actively used in the core logic | **Min-heap** (the line of waiting tickets), **hash table** (tickets by ID, accounts, roster, emails, waiting codes, rate limits), **stack** (Undo, and a second one for Redo), **doubly linked list** (Recent activity). All four are written by us. | `backend/data_structures/` and `backend/services/tickets/store.py`, `tickets/history.py`, `audit_trail.py` |
| 2 | At least two non-trivial algorithms | **Priority scheduling** with heap sift-up and sift-down, **merge sort** (used by the lists, the exports and the dashboard), **Knuth-Morris-Pratt** keyword search, **djb2 hashing** with resize and rehash. None of them comes from a library. | `backend/algorithms/`, `backend/data_structures/min_heap.py`, `hash_table.py` |
| 3 | Time and space complexity analysis for the key operations and algorithms | A full table with the reason for each line, and measured times. | [complexity-analysis.md](complexity-analysis.md) |
| 4 | Realistic data volumes (500 to 1,000 records or more), with acceptable performance | Tools > "Load 1,000 sample tickets" fills the system with realistic tickets. Tools > "Run performance test" measures the heap and the hash table on 1,000, 5,000 and 10,000 tickets. Every list is paged, and the waiting list reads only the page it shows. | `backend/tools/`, the Tools page, [complexity-analysis.md](complexity-analysis.md) |
| 5 | Modular, well-commented code with consistent naming | Folders by job (`routes`, `services`, `data_structures`, `algorithms`, `database`, and in the frontend `css`, `js`, `pages`). Every file starts with a comment that says what it is for. Python files use `snake_case`, JavaScript functions use `camelCase`, and file names in the frontend use `kebab-case`. | The folder map in the [README](../README.md) |
| 6 | A functional user interface | A web app: HTML, CSS and JavaScript in the browser, talking to the Python (Flask) backend. It works on a computer, a tablet and a phone, in light and dark mode. | `frontend/` |
| 7 | Unit or integration tests of the critical paths | About 270 automatic tests: every data structure and algorithm, the ticket rules (add, process, hand over, undo, redo), the accounts, the roster, the emailed codes, the audit trail, the CSV and PDF reports, and the web routes with their roles. | `tests/` (run `run_tests.bat`) |

## Recommended technology stack

| Item | Status |
| --- | --- |
| Language | Python |
| Version control | Git and GitHub. See [guide-github.txt](guide-github.txt) for the steps. |
| Persistence | SQLite (`database/`) |
| Web framework | Flask |
| Libraries only for UI and I/O | Yes. The only library to install is Flask. Python's standard library is used for SQLite, CSV files, password hashing (`hashlib`) and email (`smtplib`). The heap, hash table, stack, linked list, merge sort, KMP and the PDF writer are our own code. |

## Extra features (beyond the criteria)

- Three roles (administrator, IT staff, faculty), and each one sees and can do only its own things.
- A faculty roster (employee ID, first name, middle initial, last name): only people the administrator added can ask for an account, and the administrator approves each one.
- Create account (type the employee ID and the name fills in) and Forgot password, with a 6 digit code sent by Gmail in a tidy email (codes expire, work once, and are limited).
- Audit trail of every login, account change and ticket action, with CSV and PDF export.
- Undo and Redo, and a recorded handover when another IT staff member takes over a ticket.
- A bell with the newest 15 notifications, like Facebook: clicking the bell marks them all as read.
- Pictures on tickets and profiles, notes, search by ID or keyword, filters, live updates.
- Passwords stored as salted PBKDF2 hashes, login lockout, rate limits, a check header against forged requests.
- Online hosting (PythonAnywhere), with the data kept outside the code so an update never touches it.
- A 3D animated login page, dark mode, and phone layouts.
