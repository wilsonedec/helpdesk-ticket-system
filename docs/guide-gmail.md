# Guide: setting up Gmail for the codes

The system sends the 6 digit codes (Create account, Forgot password) and the account emails (request received, approved, rejected).
Gmail sends them for you. For that you need **one** Gmail account and an **App password**. You do this once.

You do **not** need a Gmail account for every faculty member. They only receive the emails at the address they already have.

## A. Choose the Gmail account

Create a new Gmail for the system, for example `cmdi.helpdesk@gmail.com`, and do not use your personal one.
The name of this account is what people see as the sender.

## B. Turn on 2-Step Verification

1. Log in to that Gmail and open **myaccount.google.com**.
2. Open **Security**.
3. Find **2-Step Verification** and turn it on. Google asks for a phone number first. After that you can also use an authenticator app.

Without 2-Step Verification, the App password option does not appear.

## C. Make the App password

1. Open **myaccount.google.com/apppasswords**. If you cannot find it, search for "App passwords" at the top of myaccount.google.com.
2. In **App name** type `Helpdesk` and press **Create**.
3. Google shows 16 letters, for example `abcd efgh ijkl mnop`. **Copy them now.** They are shown only once.
   This is not your normal Gmail password. Do not give it to anybody.

If the page says "The setting you are looking for is not available for your account", then 2-Step Verification is not fully on yet,
or you are logged in to the wrong account. Check both.

## D. Put it in the system

1. Open `mail_settings.txt`:
   - **On PythonAnywhere:** Files > `helpdesk_data` > `mail_settings.txt`. The file appears after the first time the site opens.
   - **On your own computer:** `database\mail_settings.txt`.
2. Fill in the lines:

   ```
   mode = gmail
   gmail_address = cmdi.helpdesk@gmail.com
   app_password = abcd efgh ijkl mnop
   sender_name = CMDI Helpdesk
   ```

3. Press **Save**. You do not need to Reload, because the file is read every time an email is sent.

The PC and the live site each have their own `mail_settings.txt`. Fill in both.
For testing on your own computer without Gmail, use `mode = console`: the code is then printed in the black window of `run.bat`, not emailed.

## E. Test it

1. Log in as the administrator.
2. Open Users, find your account, press **Email**, type your email and save.
3. Open **Tools > Email**. It should say "Codes are sent from (your Gmail)".
4. Press **Send a test email to me**. It should arrive in your inbox (look in Spam too).

## F. If something is wrong

| Message or problem | What to do |
| --- | --- |
| "Gmail refused the login" | The `gmail_address` or the `app_password` is wrong. Copy the App password again, and make sure 2-Step Verification is on. |
| "The email could not be sent" | There is no internet, or the network blocks it. On a free PythonAnywhere account only Gmail is allowed for email, which is why we use Gmail. Try again in a few minutes. |
| The code did not arrive | Look in Spam. Wait one minute before asking again. |
| You want a new password | Make a new App password, put it in the file, and delete the old one at myaccount.google.com/apppasswords. |

## Reminders

- Never upload `mail_settings.txt` to GitHub. It is already in `.gitignore`. If you ever see it on GitHub, delete it there and make a new App password.
- Gmail limits how many emails you can send a day. It is enough for a school.
