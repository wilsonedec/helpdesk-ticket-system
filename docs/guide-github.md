# Guide: putting the project on GitHub

The course asks for Git and GitHub as the version control. One person of the group does Part A and Part B. After that, everybody uses Part C and Part D.

## A. Once only

1. Install Git from **git-scm.com/downloads** (click Next on every screen).
2. Create an account at **github.com** if you do not have one.
3. Press **+** at the top > **New repository**:
   - Repository name: `helpdesk-ticket-system`
   - Choose **Private** if you do not want others to see it. Then add your instructor as a collaborator.
   - Do **not** tick "Add a README" or ".gitignore". The project already has them.
   - Press **Create repository**.
4. Copy the link that appears, for example `https://github.com/your-name/helpdesk-ticket-system.git`.
5. Tell Git who you are. Open a Command Prompt and type these two lines, with your own name and the email of your GitHub account:

   ```
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

   Without this, the first `git commit` stops with "Author identity unknown".

## B. Upload the project

Use a folder that is **not** inside OneDrive. OneDrive can leave files empty on your computer, and then Git would upload empty files.

1. Open the project folder (the one with `run.bat`), click the address bar, type `cmd` and press Enter.
2. Type these lines, one at a time:

   ```
   git init
   git add .
   git commit -m "First version of the Helpdesk Ticket System"
   git branch -M main
   git remote add origin PASTE-THE-LINK-HERE
   git push -u origin main
   ```

   The first `git push` opens a window to log in to GitHub. Follow it.
   Many lines that say "LF will be replaced by CRLF" are only warnings. They are not errors.
3. Refresh the repository page on GitHub. The files should be there.
   `helpdesk.db`, `buildings.txt` and `mail_settings.txt` must **not** be there (`.gitignore` keeps them out).
   If you see `mail_settings.txt` on GitHub, delete it there at once and make a new Gmail App password.

## C. Every day

After you change code:

```
git add .
git commit -m "A short sentence about what changed"
git push
```

To get what a teammate did:

```
git pull
```

Write clear messages, for example "Fix the code box layout", not "update" or "asdf". The instructor can read the history and see who did what.
Never commit the database or any password.

## D. Working as a group

- Add the teammates as collaborators: **Settings > Collaborators > Add people**.
- Each person works in their own branch:

  ```
  git checkout -b name-of-the-feature
  (edit the files, then)
  git add .
  git commit -m "What changed"
  git push -u origin name-of-the-feature
  ```

  On GitHub, press **Compare & pull request**, and one of you reviews and presses **Merge**.
- Commit often, with clear messages.

## E. The link for the instructor

Put the link of the repository at the top of the README, and give it to the instructor.
