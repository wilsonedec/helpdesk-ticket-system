"""The emailed codes (rules, limits), the Gmail settings file, the wording of the emails, and the names in the roster."""
import contextlib
import io
import os
import tempfile
import unittest

from backend.errors import TooManyAttempts, ValidationError
from backend.services.mailer import Mailer, MailNotReady, read_mail_settings
from datetime import datetime

from backend.services import emails
from backend.services.accounts.names import split_legacy
from backend.services.accounts.roster import clean_person, make_full_name
from backend.services.accounts.codes import CodeBook


class Clock:
    """A clock the test can move forward."""
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class CodeBookTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.book = CodeBook(clock=self.clock)

    def test_a_right_code_works_once(self):
        code = self.book.issue("signup", "a@x.com", "pc1")
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        self.assertTrue(self.book.check("signup", "a@x.com", code))
        with self.assertRaises(ValidationError):
            self.book.check("signup", "a@x.com", code)

    def test_a_code_is_for_one_purpose_and_one_email(self):
        code = self.book.issue("signup", "a@x.com", "pc1")
        for purpose, email in (("reset", "a@x.com"), ("signup", "b@x.com")):
            with self.assertRaises(ValidationError):
                self.book.check(purpose, email, code)

    def test_the_code_expires_after_10_minutes(self):
        code = self.book.issue("reset", "a@x.com", "pc1")
        self.clock.now += 10 * 60 + 1
        with self.assertRaises(ValidationError):
            self.book.check("reset", "a@x.com", code)

    def test_five_wrong_guesses_cancel_the_code(self):
        code = self.book.issue("reset", "a@x.com", "pc1")
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            with self.assertRaises(ValidationError):
                self.book.check("reset", "a@x.com", wrong)
        with self.assertRaises(ValidationError):
            self.book.check("reset", "a@x.com", code)               # even the right one is cancelled now

    def test_a_new_code_needs_a_short_wait_and_the_old_code_stops_working(self):
        first = self.book.issue("reset", "a@x.com", "pc1")
        with self.assertRaises(TooManyAttempts):
            self.book.issue("reset", "a@x.com", "pc1")
        self.clock.now += 61
        second = self.book.issue("reset", "a@x.com", "pc1")
        if first != second:
            with self.assertRaises(ValidationError):
                self.book.check("reset", "a@x.com", first)

    def test_one_email_can_ask_only_5_times_an_hour_and_one_computer_15(self):
        for _ in range(5):
            self.book.issue("reset", "a@x.com", "pc1")
            self.clock.now += 61
        with self.assertRaises(TooManyAttempts):
            self.book.issue("reset", "a@x.com", "pc1")
        for number in range(9):                                       # the computer already asked 6 times (the refused one counts too)
            self.book.issue("reset", f"user{number}@x.com", "pc1")
        with self.assertRaises(TooManyAttempts):
            self.book.issue("reset", "other@x.com", "pc1")
        self.book.issue("reset", "other@x.com", "pc2")                # another computer is fine

    def test_the_code_itself_is_not_kept(self):
        code = self.book.issue("signup", "a@x.com", "pc1")
        self.assertNotIn(code, str(self.book._waiting.get("signup:a@x.com")))


class MailSettingsTests(unittest.TestCase):
    def write(self, text):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "mail_settings.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_the_file_is_read_without_comments(self):
        path = self.write("# note\nmode = gmail\n\ngmail_address = a@gmail.com\napp_password = abcd efgh\n")
        self.assertEqual(read_mail_settings(path), {"mode": "gmail", "gmail_address": "a@gmail.com", "app_password": "abcd efgh"})

    def test_status_says_what_is_missing(self):
        self.assertFalse(Mailer(self.write("mode = gmail\n")).status()["ready"])
        self.assertTrue(Mailer(self.write("mode = gmail\ngmail_address = a@gmail.com\napp_password = x\n")).status()["ready"])
        self.assertFalse(Mailer(self.write("mode = off\n")).status()["ready"])
        self.assertTrue(Mailer(self.write("mode = console\n")).status()["ready"])

    def test_sending_without_settings_gives_a_clear_error(self):
        with self.assertRaises(MailNotReady):
            Mailer(self.write("mode = gmail\n")).send("a@x.com", "s", "b")

    def test_console_mode_prints_the_email(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            Mailer(self.write("mode = console\n")).send("a@x.com", "Subject here", "Body here")
        self.assertIn("Body here", buffer.getvalue())


class NameTests(unittest.TestCase):
    def test_the_full_name_is_made_from_the_two_parts(self):
        self.assertEqual(make_full_name("Maria", "Santos"), "Maria Santos")
        self.assertEqual(make_full_name("Maria Luisa", "De la Cruz"), "Maria Luisa De la Cruz")

    def test_the_parts_are_cleaned(self):
        person = clean_person(" 2026-0001 ", "  maria   luisa ", " Santos ", "IT Building")
        self.assertEqual((person["employee_id"], person["first_name"], person["last_name"]), ("2026-0001", "maria luisa", "Santos"))
        self.assertEqual(person["full_name"], "maria luisa Santos")

    def test_the_employee_id_and_the_names_are_needed(self):
        for args in (("", "A", "B", ""), ("2026-0001", "", "B", ""), ("2026-0001", "A", "", ""),
                     ("20", "A", "B", ""), ("2026 0001", "A", "B", ""), ("2026-0001", "A1", "B", ""),
                     ("2026-0001", "A" * 26, "B", "")):
            with self.assertRaises(ValidationError, msg=args):
                clean_person(*args)

    def test_accents_are_kept(self):
        self.assertEqual(clean_person("2026-0003", "Pilar", "Fandiño", "")["last_name"], "Fandiño")

    def test_a_name_saved_in_one_piece_is_split_and_a_lone_initial_is_dropped(self):
        self.assertEqual(split_legacy("Maria Santos"), ("Maria", "Santos"))
        self.assertEqual(split_legacy("Maria Luisa Santos"), ("Maria Luisa", "Santos"))
        self.assertEqual(split_legacy("Melvin E. Agnote"), ("Melvin", "Agnote"))
        self.assertEqual(split_legacy("Cher"), ("Cher", ""))


class EmailWordingTests(unittest.TestCase):
    MORNING = datetime(2026, 11, 26, 9, 0)
    AFTERNOON = datetime(2026, 11, 26, 14, 0)
    EVENING = datetime(2026, 11, 26, 20, 0)

    def test_the_greeting_follows_the_time_of_day(self):
        self.assertEqual(emails.greeting(self.MORNING), "Good morning")
        self.assertEqual(emails.greeting(self.AFTERNOON), "Good afternoon")
        self.assertEqual(emails.greeting(self.EVENING), "Good evening")

    def test_the_code_email_greets_the_person_and_shows_the_code(self):
        subject, text, html = emails.signup_code("Maria Santos", "123456", now=self.MORNING)
        self.assertIn("Good morning, Maria Santos.", text)
        self.assertIn("123456", text)
        self.assertIn("approved", text)                                # it says the administrator approves the account
        self.assertIn("123456", html)
        self.assertIn("<html", html)
        self.assertIn("sign up code", subject)

    def test_every_email_has_a_text_and_an_html_version(self):
        for message in (emails.signup_code("A B", "111111"), emails.reset_code("A B", "111111"), emails.reset_code(None, "111111"),
                        emails.request_received("A B", "2026-0001"), emails.approved("A B", "2026-0001", "https://x.test/login"),
                        emails.approved("A B", "2026-0001", ""), emails.rejected("A B")):
            subject, text, html = message
            self.assertTrue(subject and text.strip() and html.strip())
            self.assertIn("CMDI Helpdesk", text)

    def test_the_approved_email_has_the_username_and_the_address(self):
        _, text, html = emails.approved("Maria Santos", "2026-0001", "https://x.test/login", now=self.AFTERNOON)
        for part in ("Good afternoon, Maria Santos.", "2026-0001", "https://x.test/login"):
            self.assertIn(part, text)
            self.assertIn(part, html)

    def test_names_are_escaped_in_the_html(self):
        _, _, html = emails.signup_code("<script>x</script>", "123456")
        self.assertNotIn("<script>", html)


if __name__ == "__main__":
    unittest.main()
