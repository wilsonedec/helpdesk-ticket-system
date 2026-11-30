# Guide: the live site on PythonAnywhere

PythonAnywhere is the free web host that runs the system online. In this guide the username is `markedec`, so the site is
`https://markedec.pythonanywhere.com`. If your username is different, change `markedec` everywhere.

Where things live on the host:

| What | Where |
| --- | --- |
| The code | `/home/markedec/HelpdeskTicketSystem/` |
| The database, the pictures, `buildings.txt`, `mail_settings.txt` | `/home/markedec/helpdesk_data/` (outside the code, so an update never touches them) |

## A. The first time

1. Get the project as a zip: the `HelpdeskTicketSystem.zip` of the project, or on GitHub **Code > Download ZIP**.
2. On the **Files** tab (in `/home/markedec/`), press **Upload a file** and choose the zip.
3. Open a **Bash console** and unzip it:

   ```
   cd /home/markedec
   unzip HelpdeskTicketSystem.zip
   ```

   If the zip came from GitHub, the folder is called `helpdesk-ticket-system-main`. Rename it:
   `mv helpdesk-ticket-system-main HelpdeskTicketSystem`. The folder must be called `HelpdeskTicketSystem`.
4. On the **Web** tab press **Add a new web app**, choose **Manual configuration**, and pick Python 3.10 or newer.
5. Set both **Source code** and **Working directory** to `/home/markedec/HelpdeskTicketSystem`.
6. Click the **WSGI configuration file** link. Delete everything in it. Open `pythonanywhere_wsgi.py` from the project, copy all of it, and paste it there. Press **Save**.
7. Turn on **Force HTTPS**.
8. Press the green **Reload** button, open `https://markedec.pythonanywhere.com`, and press Ctrl+F5.
   The first visit shows the Setup page, where you make the administrator account.
9. Set up Gmail in `helpdesk_data/mail_settings.txt` (see [guide-gmail.md](guide-gmail.md)).
10. Log in as the administrator, open **Users > Faculty roster**, and press **Load CMDI list** (or Add faculty, or Import CSV).
    The faculty can then ask for an account with their employee ID, and you approve each request.

## B. Updating the site with a new version

1. Download the new zip to your computer.
2. (Safe) Back up the database. In a Bash console:

   ```
   cp /home/markedec/helpdesk_data/helpdesk.db /home/markedec/helpdesk_backup.db
   ```

3. On the **Files** tab, upload the new zip to `/home/markedec/`.
4. In a Bash console, delete the old code folders first, so no old file is left behind, and then unzip:

   ```
   cd /home/markedec
   rm -rf HelpdeskTicketSystem/backend HelpdeskTicketSystem/frontend
   unzip -o HelpdeskTicketSystem.zip
   ```

   `helpdesk_data` is not inside `HelpdeskTicketSystem`, so the database, the pictures, `buildings.txt` and `mail_settings.txt` are safe.
5. On the **Web** tab press **Reload**.
6. Open the site and press Ctrl+F5.
7. If there is an error, open **Web > Log files > Error log** and read the last lines.

The database updates itself: columns that a new version needs are added the first time it opens, and the accounts you already have stay.

## C. Things to do regularly

1. **Every month:** on the Web tab press the yellow **Run until 1 month from today** button. If you do not, a free site goes to sleep.
2. **Backups:** download `helpdesk_data/helpdesk.db` now and then.
3. Never upload a database file when you update.
4. Keep the web app at **one worker**, because the heap and the hash tables live in the memory of the program.
5. The clock of the system is set to Asia/Manila (`backend/wsgi.py`).

## D. If something goes wrong

| Problem | What to do |
| --- | --- |
| The page has no style, or looks old | Press Ctrl+F5. Make sure you pressed Reload on the Web tab. |
| "Internal Server Error" | Open the Error log on the Web tab. The last lines say the file and the line. |
| "Email is not set up yet" | Fill in `helpdesk_data/mail_settings.txt` ([guide-gmail.md](guide-gmail.md)). |
| The site is gone after a month | Press **Run until 1 month from today** on the Web tab. |
| You deleted `helpdesk.db` by mistake | It cannot be brought back. Restore `helpdesk_backup.db`, or start again from the Setup page. |
