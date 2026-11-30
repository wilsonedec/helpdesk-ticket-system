"""Tests for accounts: setup, the roster, signing up, login, passwords, photos and the audit trail."""
import os
import sqlite3
import unittest

from backend.errors import AuthError, ConflictError, NotFoundError, PermissionDenied, TooManyAttempts, ValidationError
from backend.services.accounts.rate_limiter import RateLimiter
from backend.services.accounts.passwords import hash_password, password_problems, verify_password
from backend.tools.reset_admin import reset_admin_password
from tests.helpers import JPEG, PNG, ServiceTestCase

GOOD = "Passw0rdX"


class PasswordTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(password_problems(GOOD), [])
        self.assertIn("at least 8 characters", password_problems("Ab1"))
        self.assertIn("one uppercase letter", password_problems("password1"))
        self.assertIn("one lowercase letter", password_problems("PASSWORD1"))
        self.assertIn("one number", password_problems("Passwordx"))

    def test_hash_and_verify(self):
        stored = hash_password(GOOD, 1000)
        self.assertTrue(stored.startswith("pbkdf2_sha256$1000$"))
        self.assertNotIn(GOOD, stored)
        self.assertTrue(verify_password(GOOD, stored))
        self.assertFalse(verify_password("wrong", stored))
        self.assertFalse(verify_password(GOOD, "garbage"))

    def test_same_password_gets_a_different_hash_each_time(self):
        self.assertNotEqual(hash_password(GOOD, 1000), hash_password(GOOD, 1000))


class RateLimiterTests(unittest.TestCase):
    def test_allows_a_few_tries_then_waits(self):
        now = [0.0]
        limiter = RateLimiter(3, 60, clock=lambda: now[0])
        self.assertEqual([limiter.allow("pc1") for _ in range(4)], [True, True, True, False])
        self.assertTrue(limiter.allow("pc2"))                  # another computer is not affected
        now[0] = 61
        self.assertTrue(limiter.allow("pc1"))


class AccountTestCase(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.accounts.setup_admin("Wilson", "Edec", "wilson", GOOD, GOOD)

    def add_faculty(self, employee_id="2026-0001", first="Maria", last="Santos", building="IT Building", email=""):
        self.accounts.roster_add(self.admin, employee_id, first, last, building, "", email)

    def sign_up(self, employee_id="2026-0001", email="", first=None, last=None):
        """The person asks for an account. It waits for the administrator. Without names, the roster names are used."""
        return self.accounts.register_faculty(employee_id, first, last, GOOD, GOOD, email=email)

    def sign_up_and_approve(self, employee_id="2026-0001", email=""):
        user = self.sign_up(employee_id, email)
        return self.accounts.approve(self.admin, user["key"])


class StaffTests(AccountTestCase):
    def test_only_the_administrator_adds_staff_and_they_are_never_administrators(self):
        staff = self.accounts.create_staff(self.admin, "Sam", "Staff", "sam", GOOD, GOOD)
        self.assertEqual((staff["role"], staff["role_label"]), ("staff", "IT Staff"))
        self.assertEqual([u["username"] for u in self.accounts.list_staff_accounts()], ["wilson", "sam"])

    def test_staff_usernames_must_be_unique_and_valid(self):
        self.accounts.create_staff(self.admin, "Sam", "Staff", "sam", GOOD, GOOD)
        with self.assertRaises(ConflictError):
            self.accounts.create_staff(self.admin, "Another", "Sam", "SAM", GOOD, GOOD)
        with self.assertRaises(ValidationError):
            self.accounts.create_staff(self.admin, "Bad", "Name", "bad-name", GOOD, GOOD)

    def test_the_administrator_cannot_be_disabled_or_reset_from_inside(self):
        with self.assertRaises(PermissionDenied):
            self.accounts.set_active(self.admin, "wilson", False)
        with self.assertRaises(PermissionDenied):
            self.accounts.reset_password(self.admin, "wilson", "NewPassw0rd", "NewPassw0rd")


class RosterTests(AccountTestCase):
    def roster_row_in_database(self, employee_id="2026-0001"):
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))
        try:
            return conn.execute("SELECT full_name, first_name, last_name FROM roster WHERE employee_key = ?", (employee_id.lower(),)).fetchone()
        finally:
            conn.close()

    def test_add_one_person(self):
        self.add_faculty()
        row = self.accounts.roster_overview()[0]
        self.assertEqual((row["employee_id"], row["full_name"], row["building"], row["status"]),
                         ("2026-0001", "Maria Santos", "IT Building", "Not signed up yet"))
        self.assertEqual((row["first_name"], row["last_name"]), ("Maria", "Santos"))
        self.assertNotIn("middle_initial", row)

    def test_roster_rules(self):
        self.add_faculty()
        with self.assertRaises(ConflictError):
            self.add_faculty("2026-0001")                        # the same ID again
        for bad in (("", "Maria", "Santos", "IT"), ("2", "Maria", "Santos", "IT"), ("2026 0005", "Maria", "Santos", "IT"),
                    ("2026-0005", "", "Santos", "IT"), ("2026-0005", "Maria", "", "IT"), ("2026-0005", "M4ria", "Santos", "IT"),
                    ("2026-0005", "Maria", "Santos", "b" * 41)):
            with self.assertRaises(ValidationError, msg=bad):
                self.accounts.roster_add(self.admin, *bad)
        with self.assertRaises(ConflictError):
            self.accounts.roster_add(self.admin, "wilson", "Wilson", "Edec", "IT Building")   # an account already uses it

    def test_an_email_belongs_to_one_person(self):
        self.add_faculty(email="maria@gmail.com")
        with self.assertRaises(ConflictError):
            self.add_faculty("2026-0002", "Jose", "Reyes", email="MARIA@gmail.com")

    def test_edit_a_person(self):
        self.add_faculty()
        self.accounts.roster_update(self.admin, "2026-0001", "Maria", "Santos-Cruz", "Library", "Librarian", "maria@gmail.com")
        row = self.accounts.roster_overview()[0]
        self.assertEqual((row["full_name"], row["building"], row["position"], row["email"]),
                         ("Maria Santos-Cruz", "Library", "Librarian", "maria@gmail.com"))
        self.assertEqual(self.roster_row_in_database(), ("Maria Santos-Cruz", "Maria", "Santos-Cruz"))

    def test_the_roster_is_listed_by_last_name(self):
        self.add_faculty("2026-0001", "Zed", "Alvarez")
        self.add_faculty("2026-0002", "Amy", "Cruz")
        self.add_faculty("2026-0003", "Bea", "Alvarez")
        self.assertEqual([r["employee_id"] for r in self.accounts.roster_overview()], ["2026-0003", "2026-0001", "2026-0002"])

    def test_import_adds_the_good_rows_and_reports_the_bad_ones(self):
        self.add_faculty("2026-0001")
        text = ("employee_id,first_name,last_name,building\n"
                "2026-0002,Jose,Reyes,Main Building\n"
                "2026-0001,Maria,Again,IT Building\n"          # already in the roster
                "2026 0003,Bad,Id,IT Building\n"                # not a valid ID
                "2026-0004,,Cruz,IT Building\n"                 # no first name
                "2026-0005,Carla,Cruz,Library\n"
                "2026-0005,Carla,Twice,Library\n"               # twice in the file
                "wilson,Wilson,Edec,IT Building\n"              # an account already uses it
                ",,,\n")
        result = self.accounts.roster_import(self.admin, text)
        self.assertEqual(result["added"], 2)
        self.assertEqual([s["line"] for s in result["skipped"]], [3, 4, 5, 7, 8])
        self.assertEqual([r["employee_id"] for r in self.accounts.roster_overview()], ["2026-0005", "2026-0002", "2026-0001"])   # by last name

    def test_import_needs_the_right_columns_and_a_sensible_size(self):
        for bad in ("", "id,name\n1,2\n", "employee_id,building\n2026-0001,Library\n",
                    "employee_id,full_name,building\n2026-0001,Maria Santos,IT\n"):         # the old one-column name is not accepted
            with self.assertRaises(ValidationError):
                self.accounts.roster_import(self.admin, bad)
        with self.assertRaises(ValidationError):
            self.accounts.roster_import(self.admin, "employee_id,first_name,last_name\n" + "2026-0001,Maria,Santos\n" * 20000)

    def test_import_accepts_a_file_saved_by_excel(self):
        text = "\ufeffEmployee_ID, First_Name ,Last_Name,BUILDING\r\n2026-0002,Jose,Reyes,Main Building\r\n"
        self.assertEqual(self.accounts.roster_import(self.admin, text)["added"], 1)

    def test_the_other_columns_are_optional_in_a_file(self):
        result = self.accounts.roster_import(self.admin, "employee_id,first_name,last_name\n2026-0002,Jose,Reyes\n")
        self.assertEqual(result["added"], 1)
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Jose Reyes")

    def test_a_leftover_middle_initial_column_is_ignored(self):
        result = self.accounts.roster_import(self.admin, "employee_id,first_name,middle_initial,last_name\n2026-0002,Melvin,E,Agnote\n")
        self.assertEqual(result["added"], 1)
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Melvin Agnote")

    def test_remove_from_the_roster(self):
        self.add_faculty()
        self.accounts.roster_remove(self.admin, "2026-0001")
        self.assertEqual(self.accounts.roster_overview(), [])
        with self.assertRaises(NotFoundError):
            self.accounts.roster_remove(self.admin, "2026-0001")

    def test_a_person_with_an_account_cannot_be_removed(self):
        self.add_faculty()
        self.sign_up()
        with self.assertRaises(ConflictError):
            self.accounts.roster_remove(self.admin, "2026-0001")

    def test_the_roster_is_saved(self):
        self.add_faculty()
        self.reload()
        row = self.accounts.roster_overview()[0]
        self.assertEqual((row["first_name"], row["last_name"]), ("Maria", "Santos"))

    def test_a_roster_saved_with_one_full_name_is_split_into_parts(self):
        self.add_faculty()
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))     # make it look like the first version: one name, no parts
        conn.execute("UPDATE roster SET first_name = '', last_name = '', full_name = 'Jose Luis P. Reyes'")
        conn.commit()
        conn.close()
        self.reload()
        row = self.accounts.roster_overview()[0]
        self.assertEqual((row["first_name"], row["last_name"], row["full_name"]), ("Jose Luis", "Reyes", "Jose Luis Reyes"))
        self.assertEqual(self.roster_row_in_database(), ("Jose Luis Reyes", "Jose Luis", "Reyes"))        # and the database is corrected too

    def test_a_name_saved_with_an_initial_loses_it_at_start(self):
        self.add_faculty("2026-0009", "Melvin", "Agnote")
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))
        conn.execute("UPDATE roster SET full_name = 'Melvin E. Agnote'")
        conn.commit()
        conn.close()
        self.reload()
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Melvin Agnote")
        self.assertEqual(self.roster_row_in_database("2026-0009")[0], "Melvin Agnote")


class FacultySignUpTests(AccountTestCase):
    def test_lookup_shows_the_name_and_building_from_the_roster(self):
        self.add_faculty()
        found = self.accounts.lookup_employee("2026-0001")
        self.assertEqual(found, {"employee_id": "2026-0001", "full_name": "Maria Santos", "first_name": "Maria",
                                 "last_name": "Santos", "building": "IT Building"})

    def test_an_id_that_is_not_in_the_roster_cannot_sign_up(self):
        with self.assertRaises(NotFoundError) as caught:
            self.accounts.lookup_employee("2026-9999")
        self.assertEqual(caught.exception.message, "This employee ID is not in the faculty list. Ask your administrator.")
        with self.assertRaises(NotFoundError):
            self.sign_up("2026-9999")

    def test_sign_up_uses_the_roster_details_and_the_employee_id_as_username(self):
        self.add_faculty()
        user = self.sign_up("2026-0001")
        self.assertEqual((user["role"], user["role_label"], user["full_name"], user["building"], user["username"]),
                         ("faculty", "Faculty", "Maria Santos", "IT Building", "2026-0001"))
        self.assertFalse(user["approved"])
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Waiting for approval")
        self.accounts.approve(self.admin, user["key"])
        self.assertEqual(self.accounts.login("2026-0001", GOOD)["full_name"], "Maria Santos")
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Account created")

    def test_the_person_can_correct_their_name_and_the_administrator_and_the_database_follow(self):
        self.add_faculty("2026-0001", "Maria", "Sanots")                          # the administrator made a typing mistake
        user = self.sign_up("2026-0001", first="  Maria  Luisa ", last="Santos")
        self.assertEqual((user["first_name"], user["last_name"], user["full_name"]), ("Maria Luisa", "Santos", "Maria Luisa Santos"))
        row = self.accounts.roster_overview()[0]                                  # the administrator already sees the corrected name
        self.assertEqual((row["full_name"], row["status"]), ("Maria Luisa Santos", "Waiting for approval"))
        self.accounts.approve(self.admin, user["key"])
        self.assertEqual(self.roster_row_in_database(), ("Maria Luisa Santos", "Maria Luisa", "Santos"))     # the roster in the database too
        self.reload()
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Maria Luisa Santos")
        self.assertEqual(self.accounts.get("2026-0001")["full_name"], "Maria Luisa Santos")

    def roster_row_in_database(self, employee_id="2026-0001"):
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))
        try:
            return conn.execute("SELECT full_name, first_name, last_name FROM roster WHERE employee_key = ?", (employee_id.lower(),)).fetchone()
        finally:
            conn.close()

    def test_a_rejected_request_does_not_change_the_roster_name(self):
        self.add_faculty()
        self.sign_up(first="Someone", last="Else")
        self.accounts.reject(self.admin, "2026-0001")
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Maria Santos")
        self.assertEqual(self.roster_row_in_database(), ("Maria Santos", "Maria", "Santos"))

    def test_bad_names_are_refused_when_signing_up(self):
        self.add_faculty()
        for first, last in (("M4ria", "Santos"), ("Maria", "S" * 26), ("Maria", "<b>")):
            with self.assertRaises(ValidationError, msg=(first, last)):
                self.sign_up(first=first, last=last)
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Not signed up yet")

    def test_editing_your_own_name_later_also_changes_the_roster_and_the_database(self):
        self.add_faculty()
        user = self.sign_up_and_approve()
        self.accounts.change_name(user, "Maria Luisa", "Santos-Cruz")
        self.assertEqual(self.roster_row_in_database(), ("Maria Luisa Santos-Cruz", "Maria Luisa", "Santos-Cruz"))
        self.assertEqual(self.accounts.roster_overview()[0]["full_name"], "Maria Luisa Santos-Cruz")

    def test_the_employee_id_is_found_in_any_case(self):
        self.add_faculty("EMP-0001")
        self.assertEqual(self.sign_up("emp-0001")["username"], "EMP-0001")

    def test_an_id_can_only_sign_up_once(self):
        self.add_faculty()
        self.sign_up()
        with self.assertRaises(ConflictError) as caught:
            self.sign_up()
        self.assertEqual(caught.exception.message, "A request for this person is already waiting for the administrator.")
        with self.assertRaises(ConflictError):
            self.accounts.lookup_employee("2026-0001")
        self.accounts.approve(self.admin, "2026-0001")
        with self.assertRaises(ConflictError) as again:
            self.sign_up()
        self.assertEqual(again.exception.message, "An account already exists for this person.")

    def test_the_password_rules_apply(self):
        self.add_faculty()
        with self.assertRaises(ValidationError):
            self.accounts.register_faculty("2026-0001", "Maria", "Santos", "weak", "weak")
        with self.assertRaises(ValidationError):
            self.accounts.register_faculty("2026-0001", "Maria", "Santos", GOOD, "Different1")
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Not signed up yet")

    def test_the_building_comes_back_after_a_restart(self):
        self.add_faculty()
        self.sign_up_and_approve()
        self.reload()
        self.assertEqual(self.accounts.get("2026-0001")["building"], "IT Building")

    def test_an_account_saved_with_an_initial_in_the_name_loses_it_at_start(self):
        self.add_faculty("2026-0009", "Melvin", "Agnote")
        self.sign_up_and_approve("2026-0009")
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))
        conn.execute("UPDATE users SET full_name = 'Melvin E. Agnote' WHERE username_key = '2026-0009'")
        conn.commit()
        conn.close()
        self.reload()
        self.assertEqual(self.accounts.get("2026-0009")["full_name"], "Melvin Agnote")


class ApprovalTests(AccountTestCase):
    def test_a_new_account_cannot_log_in_until_the_administrator_approves_it(self):
        self.add_faculty()
        self.sign_up()
        with self.assertRaises(AuthError) as caught:
            self.accounts.login("2026-0001", GOOD)
        self.assertIn("waiting for the administrator", caught.exception.message)
        with self.assertRaises(AuthError) as wrong:                         # a wrong password gets the usual message
            self.accounts.login("2026-0001", "Nope12345")
        self.assertNotIn("waiting", wrong.exception.message)
        self.accounts.approve(self.admin, "2026-0001")
        self.assertEqual(self.accounts.login("2026-0001", GOOD)["username"], "2026-0001")

    def test_the_waiting_requests_are_counted(self):
        self.add_faculty("2026-0001")
        self.add_faculty("2026-0002", "Jose", "Reyes")
        self.assertEqual(self.accounts.pending_count(), 0)
        self.sign_up("2026-0001")
        self.sign_up("2026-0002")
        self.assertEqual(self.accounts.pending_count(), 2)
        self.accounts.approve(self.admin, "2026-0001")
        self.assertEqual(self.accounts.pending_count(), 1)

    def test_a_request_waits_across_a_restart(self):
        self.add_faculty()
        self.sign_up()
        self.reload()
        self.assertEqual(self.accounts.pending_count(), 1)
        with self.assertRaises(AuthError):
            self.accounts.login("2026-0001", GOOD)

    def test_approving_twice_is_refused(self):
        self.add_faculty()
        self.sign_up_and_approve()
        with self.assertRaises(ConflictError):
            self.accounts.approve(self.admin, "2026-0001")

    def test_rejecting_removes_the_request_and_the_person_can_ask_again(self):
        self.add_faculty()
        self.sign_up(email="maria@gmail.com")
        removed = self.accounts.reject(self.admin, "2026-0001")
        self.assertEqual(removed["email"], "maria@gmail.com")
        self.assertEqual(self.accounts.pending_count(), 0)
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Not signed up yet")
        with self.assertRaises(AuthError):
            self.accounts.login("2026-0001", GOOD)
        self.sign_up(email="maria@gmail.com")                          # the email is free again
        self.assertEqual(self.accounts.pending_count(), 1)

    def test_an_approved_account_cannot_be_rejected(self):
        self.add_faculty()
        self.sign_up_and_approve()
        with self.assertRaises(ConflictError):
            self.accounts.reject(self.admin, "2026-0001")

    def test_a_waiting_account_cannot_be_disabled_and_cannot_use_forgot_password(self):
        self.add_faculty()
        self.sign_up(email="maria@gmail.com")
        with self.assertRaises(ConflictError):
            self.accounts.set_active(self.admin, "2026-0001", False)
        self.assertIsNone(self.accounts.account_for_email("maria@gmail.com"))
        self.accounts.approve(self.admin, "2026-0001")
        self.assertIsNotNone(self.accounts.account_for_email("maria@gmail.com"))

    def test_the_approval_is_in_the_audit_trail(self):
        self.add_faculty()
        self.sign_up()
        self.accounts.approve(self.admin, "2026-0001")
        actions = [row["action"] for row in self.audit.page("account")["items"]]
        self.assertIn("Asked for an account", actions)
        self.assertIn("Approved account", actions)

    def test_the_roster_keeps_the_email_that_was_confirmed(self):
        self.add_faculty()
        self.sign_up(email="maria@gmail.com")
        self.accounts.approve(self.admin, "2026-0001")
        self.assertEqual(self.accounts.roster_overview()[0]["email"], "maria@gmail.com")


class LoginTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.now = 1000.0
        self.accounts._clock = lambda: self.now

    def test_login_works_ignoring_case_of_the_username(self):
        self.assertEqual(self.accounts.login("Wilson", GOOD)["key"], "wilson")

    def test_wrong_password_and_unknown_user_give_the_same_message(self):
        with self.assertRaises(AuthError) as wrong:
            self.accounts.login("wilson", "Nope12345")
        with self.assertRaises(AuthError) as unknown:
            self.accounts.login("nobody", "Nope12345")
        self.assertEqual(wrong.exception.message, unknown.exception.message)

    def test_a_disabled_account_cannot_log_in_until_it_is_enabled_again(self):
        self.add_faculty()
        self.sign_up_and_approve()
        self.accounts.set_active(self.admin, "2026-0001", False)
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Disabled")
        with self.assertRaises(AuthError):
            self.accounts.login("2026-0001", GOOD)
        self.accounts.set_active(self.admin, "2026-0001", True)
        self.assertEqual(self.accounts.login("2026-0001", GOOD)["username"], "2026-0001")

    def test_five_wrong_attempts_lock_the_account_for_a_minute(self):
        for _ in range(5):
            with self.assertRaises(AuthError):
                self.accounts.login("wilson", "Nope12345")
        with self.assertRaises(TooManyAttempts):
            self.accounts.login("wilson", GOOD)            # even the right password is refused while locked
        self.now += 61
        self.assertEqual(self.accounts.login("wilson", GOOD)["username"], "wilson")

    def test_a_good_login_clears_the_failed_attempts(self):
        for _ in range(4):
            with self.assertRaises(AuthError):
                self.accounts.login("wilson", "Nope12345")
        self.accounts.login("wilson", GOOD)
        for _ in range(4):
            with self.assertRaises(AuthError):
                self.accounts.login("wilson", "Nope12345")
        self.assertEqual(self.accounts.login("wilson", GOOD)["username"], "wilson")

    def test_logins_and_failures_are_in_the_audit_trail(self):
        with self.assertRaises(AuthError):
            self.accounts.login("wilson", "Nope12345")
        self.accounts.login("wilson", GOOD)
        self.accounts.logout(self.admin)
        actions = [e["action"] for e in self.audit.page("account")["items"]]
        self.assertEqual(actions[:3], ["Logged out", "Logged in", "Failed login"])
        self.assertEqual(actions[-1], "Setup complete")


class NameTests(AccountTestCase):
    def test_a_person_can_edit_their_own_name(self):
        staff = self.accounts.create_staff(self.admin, "Sam", "Staff", "sam", GOOD, GOOD)
        updated = self.accounts.change_name(staff, "  Samuel ", "  Staff  ")
        self.assertEqual(updated["full_name"], "Samuel Staff")                     # extra spaces are cleaned
        self.assertEqual(self.accounts.get("sam")["full_name"], "Samuel Staff")
        entry = self.audit.page("account")["items"][0]
        self.assertEqual((entry["action"], entry["details"]), ("Changed name", "Sam Staff to Samuel Staff"))

    def test_the_new_name_is_kept_after_a_restart(self):
        self.accounts.change_name(self.admin, "Alice", "Renamed")
        self.reload()
        self.assertEqual(self.accounts.get(self.admin["key"])["full_name"], "Alice Renamed")

    def test_bad_names_and_the_same_name_are_refused(self):
        with self.assertRaises(ValidationError):
            self.accounts.change_name(self.admin, "", "Renamed")
        with self.assertRaises(ValidationError):
            self.accounts.change_name(self.admin, "x" * 200, "Renamed")
        with self.assertRaises(ConflictError):
            self.accounts.change_name(self.admin, self.admin["first_name"], self.admin["last_name"])

    def test_the_first_and_last_name_are_both_needed_and_checked(self):
        for first, last in (("Wilson", ""), ("", "Edec"), ("W1lson", "Edec"), ("Wilson", "E" * 26)):
            with self.assertRaises(ValidationError, msg=(first, last)):
                self.accounts.create_staff(self.admin, first, last, "newstaff", GOOD, GOOD)

    def test_the_accounts_keep_the_name_in_two_parts(self):
        self.assertEqual((self.admin["first_name"], self.admin["last_name"], self.admin["full_name"]), ("Wilson", "Edec", "Wilson Edec"))
        staff = self.accounts.create_staff(self.admin, "Maria Luisa", "De la Cruz", "maria", GOOD, GOOD)
        self.assertEqual((staff["first_name"], staff["last_name"], staff["full_name"]), ("Maria Luisa", "De la Cruz", "Maria Luisa De la Cruz"))
        self.reload()
        self.assertEqual(self.accounts.get("maria")["last_name"], "De la Cruz")

    def test_an_account_saved_with_one_full_name_is_split_when_the_system_starts(self):
        conn = sqlite3.connect(os.path.join(self.folder, "test.db"))               # make it look like the first version
        conn.execute("UPDATE users SET first_name = '', last_name = '', full_name = 'Jose Luis Reyes' WHERE username_key = 'wilson'")
        conn.commit()
        conn.close()
        self.reload()
        user = self.accounts.public(self.accounts.get("wilson"))
        self.assertEqual((user["first_name"], user["last_name"]), ("Jose Luis", "Reyes"))
        self.assertEqual(self.accounts.change_name(user, "Jose", "Reyes")["full_name"], "Jose Reyes")


class PasswordAndPhotoTests(AccountTestCase):
    def test_reset_password_by_the_administrator_also_lifts_a_lockout(self):
        staff = self.accounts.create_staff(self.admin, "Sam", "Staff", "sam", GOOD, GOOD)
        for _ in range(5):
            with self.assertRaises(AuthError):
                self.accounts.login("sam", "Nope12345")
        self.accounts.reset_password(self.admin, staff["key"], "NewPassw0rd", "NewPassw0rd")
        self.assertEqual(self.accounts.login("sam", "NewPassw0rd")["username"], "sam")
        with self.assertRaises(ValidationError):
            self.accounts.reset_password(self.admin, staff["key"], "weak", "weak")
        with self.assertRaises(NotFoundError):
            self.accounts.reset_password(self.admin, "ghost", "NewPassw0rd", "NewPassw0rd")

    def test_change_password(self):
        with self.assertRaises(AuthError):
            self.accounts.change_password(self.admin, "WrongOne1", "NewPassw0rd", "NewPassw0rd")
        with self.assertRaises(ValidationError):
            self.accounts.change_password(self.admin, GOOD, "weak", "weak")
        with self.assertRaises(ValidationError):
            self.accounts.change_password(self.admin, GOOD, "NewPassw0rd", "Different1")
        self.accounts.change_password(self.admin, GOOD, "NewPassw0rd", "NewPassw0rd")
        with self.assertRaises(AuthError):
            self.accounts.login("wilson", GOOD)
        self.reload()
        self.assertEqual(self.accounts.login("wilson", "NewPassw0rd")["username"], "wilson")

    def test_the_administrator_can_recover_a_lost_password_from_the_command_line_tool(self):
        path = os.path.join(self.folder, "test.db")
        self.assertEqual(reset_admin_password(path, "BrandNew1"), "wilson")
        self.reload()
        self.assertEqual(self.accounts.login("wilson", "BrandNew1")["username"], "wilson")
        with self.assertRaises(ValueError):
            reset_admin_password(path, "weak")

    def test_profile_photo_is_saved_in_the_uploads_folder_and_replaced(self):
        user = self.accounts.set_photo(self.admin, JPEG)
        self.assertTrue(user["has_photo"])
        folder = os.path.join(self.folder, "uploads", "profiles")
        self.assertEqual(os.listdir(folder), [user["photo_version"]])
        self.accounts.set_photo(self.admin, PNG)
        self.assertEqual(len(os.listdir(folder)), 1)
        self.reload()
        path, mimetype = self.accounts.photo_file("wilson")
        self.assertEqual((os.path.isfile(path), mimetype), (True, "image/png"))

    def test_remove_photo_and_bad_photos(self):
        with self.assertRaises(ConflictError):
            self.accounts.remove_photo(self.admin)
        for bad in (b"", b"not a picture"):
            with self.assertRaises(ValidationError):
                self.accounts.set_photo(self.admin, bad)
        self.accounts.set_photo(self.admin, JPEG)
        self.assertFalse(self.accounts.remove_photo(self.admin)["has_photo"])
        self.assertEqual(os.listdir(os.path.join(self.folder, "uploads", "profiles")), [])
        with self.assertRaises(NotFoundError):
            self.accounts.photo_file("wilson")

    def test_account_changes_are_in_the_audit_trail(self):
        self.accounts.roster_add(self.admin, "2026-0001", "Maria", "Santos", "IT Building")
        first = self.audit.page("account")["items"][0]
        self.assertEqual((first["action"], first["username"], first["details"]), ("Added to roster", "wilson", "Maria Santos (2026-0001)"))

    def test_audit_pages(self):
        for i in range(30):
            self.audit.record("wilson", "ticket", "Added ticket", f"T-{i}")
        page = self.audit.page("ticket", 1, 20)
        self.assertEqual((page["total"], page["pages"], len(page["items"])), (30, 2, 20))
        everything = self.audit.page(None)
        self.assertGreater(everything["total"], page["total"])
        self.assertEqual(self.audit.page("nonsense")["total"], everything["total"])
        self.assertEqual(len(self.audit.export_rows("ticket")), 30)


if __name__ == "__main__":
    unittest.main()
