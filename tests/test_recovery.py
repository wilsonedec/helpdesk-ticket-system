"""The emailed codes (rules, limits), the Gmail settings file, and the short usernames made from names."""
import contextlib
import io
import os
import tempfile
import unittest

from backend.errors import TooManyAttempts, ValidationError
from backend.services.mailer import Mailer, MailNotReady, read_mail_settings
from backend.services.accounts.roster import make_handle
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


class HandleTests(unittest.TestCase):
    def test_a_short_username_is_made_from_the_first_name(self):
        self.assertEqual(make_handle("Marione Punzalanan", lambda h: False), "marione")
        self.assertEqual(make_handle("Jerome Lacap Biñas", lambda h: False), "jerome")
        self.assertEqual(make_handle("Pilar M. Fandiño", lambda h: False), "pilar")

    def test_a_taken_username_gets_the_last_initial_and_then_a_number(self):
        self.assertEqual(make_handle("John Reyes", lambda h: h == "john"), "johnr")
        self.assertEqual(make_handle("John Reyes", lambda h: h in ("john", "johnr")), "john2")
        self.assertEqual(make_handle("John Reyes", lambda h: h in ("john", "johnr", "john2")), "john3")

    def test_a_very_short_first_name_still_gives_a_valid_username(self):
        handle = make_handle("Al Cruz", lambda h: False)
        self.assertGreaterEqual(len(handle), 3)


if __name__ == "__main__":
    unittest.main()
