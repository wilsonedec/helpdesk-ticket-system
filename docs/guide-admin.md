# Guide: the administrator

There is exactly one administrator. This guide follows what the administrator does, in order.

## 1. First setup

The first time the system opens, it shows the **Setup page**. Type your **first name**, **last name**, a username, an email
(for Forgot password) and a password. This makes the administrator account and logs you in. The Setup page never appears again.

Passwords need 8 or more characters with an uppercase letter, a lowercase letter and a number.
If you forget the administrator password, run `python -m backend.tools.reset_admin` on the computer that runs the system.

## 2. IT staff

Open **Users > Accounts > Add staff**. Type the first name, the last name, a username, an email and a password.
IT staff can handle every ticket. You can switch an account off or on, set its email, or set a new password for a person who is locked out.

## 3. The faculty roster

Only people in the roster can ask for an account. Open **Users > Faculty roster**. Each person has:

| Field | Notes |
| --- | --- |
| Employee ID | For example `2026-0001`. It is also the username, and it is what the person types on Create account. It cannot be changed later. |
| First name, Last name | Two separate boxes. There is no middle initial. |
| Office (building), Position | Optional. The office is used for the tickets of that person. |
| Email | Optional. If you type it, only that email can be used to ask for the account. |

There are three ways to fill the roster:

- **Add faculty**: one person at a time.
- **Import CSV**: a file with the columns `employee_id`, `first_name` and `last_name`, and optionally `building`, `position` and `email`.
  Good rows are added, and the rows with a problem are listed with the line number, so you can fix them.
- **Load CMDI list**: adds the people of `database/cmdi_faculty.csv`. Edit that file first if the employee IDs or names are different.
  Anyone who is already in the roster is skipped, so it is safe to press it twice.

Example of the CSV:

```
employee_id,first_name,last_name,building,position,email
2026-0001,Marione,Punzalanan,Library,Librarian,
2026-0002,Gomer,Quilloy,Comlab,,
```

Save the file as CSV (UTF-8) so that names like Biñas and Fandiño keep their accents.

## 4. Requests for an account

1. A faculty member opens **Create account** and types their employee ID. Their first name and last name appear by themselves. If the name is spelled wrong, they can fix it right there.
2. They type their email, get a 6 digit code, type it, and choose a password.
3. The request now **waits for you**. A red number shows on **Users** and on the **Faculty roster** tab, and the waiting rows are at the top of the list with the name the person gave.
4. Press **Approve** or **Reject**. The person gets an email either way. They cannot log in until you approve.
5. When you approve, the name the person gave is also saved in the roster. If you reject, the roster keeps the original name, and the person can ask again.

If a name is changed later (the person uses **Edit your name**), the roster follows, so you always see the current name.

## 5. Passwords and privacy

- Nobody can read a password, including you. The system stores only a salted PBKDF2 hash, which cannot be turned back into the password.
  The administrator screens, the audit trail, the exports and the emails never contain a password.
- People choose their own password when they create the account. The approval email does not contain a password.
- If somebody forgets their password, the best way is **Forgot password** on the login page: a code goes to their own email and they choose a new one.
- **Reset password** (Users) lets you type a new password for somebody who cannot use Forgot password. You will know that one, so ask the person to change it at once with **Change password**.
- Five wrong passwords lock a username for one minute.

## 6. Everyday work

- **Notifications (the bell):** it keeps the newest 15. Clicking the bell marks all of them as read and the red number goes away. A notification is never deleted when you click it.
- **Audit trail:** every login, account change, approval and ticket action, with a CSV and a PDF export.
- **Tools:** load sample tickets, run the performance test, see what is inside the system, clean up, and reset.
- **Email:** Tools > Email shows if Gmail is ready and can send a test message ([guide-gmail.md](guide-gmail.md)).
- **Buildings:** the list of offices is a text file ([guide-buildings.md](guide-buildings.md)).
