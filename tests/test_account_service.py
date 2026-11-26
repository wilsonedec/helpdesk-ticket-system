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
        self.admin = self.accounts.setup_admin("Wilson Edec", "wilson", GOOD, GOOD)

    def add_faculty(self, employee_id="EMP-2041", name="Maria Santos", building="IT Building"):
        self.accounts.roster_add(self.admin, employee_id, name, building)

    def sign_up(self, employee_id="EMP-2041"):
        return self.accounts.register_faculty(employee_id, GOOD, GOOD)


class SetupTests(ServiceTestCase):
    def test_the_first_account_is_the_only_administrator(self):
        self.assertFalse(self.accounts.has_users())
        user = self.accounts.setup_admin("Wilson Edec", "wilson", GOOD, GOOD)
        self.assertEqual((user["role"], user["role_label"]), ("admin", "Administrator"))
        with self.assertRaises(ConflictError):
            self.accounts.setup_admin("Second Admin", "second", GOOD, GOOD)
        self.assertEqual(len(self.accounts.list_staff_accounts()), 1)

    def test_validation(self):
        bad = [("A", "wilson", GOOD, GOOD), ("Wilson Edec", "wi", GOOD, GOOD), ("Wilson Edec", "wil son", GOOD, GOOD),
               ("Wilson Edec", "w" * 21, GOOD, GOOD), ("Wilson Edec", "wilson", "short", "short"),
               ("Wilson Edec", "wilson", GOOD, "Different1"), ("", "wilson", GOOD, GOOD), ("Wilson Edec", "", GOOD, GOOD),
               ("Wilson Edec", "emp-2041", GOOD, GOOD)]
        for args in bad:
            with self.assertRaises(ValidationError, msg=args):
                self.accounts.setup_admin(*args)
        self.assertFalse(self.accounts.has_users())

    def test_the_password_is_saved_only_as_a_hash_and_the_account_survives_a_restart(self):
        self.accounts.setup_admin("Wilson Edec", "wilson", GOOD, GOOD)
        row = sqlite3.connect(os.path.join(self.folder, "test.db")).execute("SELECT password_hash FROM users").fetchone()
        self.assertTrue(row[0].startswith("pbkdf2_sha256$"))
        self.assertNotIn(GOOD, row[0])
        key = self.accounts.secret_key()
        self.reload()
        self.assertEqual(self.accounts.login("WILSON", GOOD)["username"], "wilson")
        self.assertEqual(self.accounts.secret_key(), key)


class StaffTests(AccountTestCase):
    def test_only_the_administrator_adds_staff_and_they_are_never_administrators(self):
        staff = self.accounts.create_staff(self.admin, "Sam Staff", "sam", GOOD, GOOD)
        self.assertEqual((staff["role"], staff["role_label"]), ("staff", "IT Staff"))
        self.assertEqual([u["username"] for u in self.accounts.list_staff_accounts()], ["wilson", "sam"])

    def test_staff_usernames_must_be_unique_and_valid(self):
        self.accounts.create_staff(self.admin, "Sam Staff", "sam", GOOD, GOOD)
        with self.assertRaises(ConflictError):
            self.accounts.create_staff(self.admin, "Another Sam", "SAM", GOOD, GOOD)
        with self.assertRaises(ValidationError):
            self.accounts.create_staff(self.admin, "Bad Name", "bad-name", GOOD, GOOD)

    def test_the_administrator_cannot_be_disabled_or_reset_from_inside(self):
        with self.assertRaises(PermissionDenied):
            self.accounts.set_active(self.admin, "wilson", False)
        with self.assertRaises(PermissionDenied):
            self.accounts.reset_password(self.admin, "wilson", "NewPassw0rd", "NewPassw0rd")


class RosterTests(AccountTestCase):
    def test_add_one_person(self):
        self.add_faculty()
        row = self.accounts.roster_overview()[0]
        self.assertEqual((row["employee_id"], row["full_name"], row["building"], row["status"]),
                         ("EMP-2041", "Maria Santos", "IT Building", "Not signed up yet"))

    def test_roster_rules(self):
        self.add_faculty()
        with self.assertRaises(ConflictError):
            self.add_faculty("emp-2041")                         # the same ID in another case
        for bad in (("E", "Maria Santos", "IT"), ("EMP 1", "Maria Santos", "IT"), ("EMP-5000", "M", "IT"),
                    ("EMP-5000", "Maria Santos", "b" * 41)):
            with self.assertRaises(ValidationError, msg=bad):
                self.accounts.roster_add(self.admin, *bad)
        with self.assertRaises(ConflictError):
            self.accounts.roster_add(self.admin, "wilson", "Wilson Edec", "IT Building")   # an account already uses it

    def test_import_adds_the_good_rows_and_reports_the_bad_ones(self):
        self.add_faculty("EMP-2041")
        text = ("employee_id,full_name,building\n"
                "EMP-2042,Jose Reyes,Main Building\n"
                "EMP-2041,Maria Again,IT Building\n"          # already in the roster
                "EMP 2043,Bad Id,IT Building\n"                # not a valid ID
                "EMP-2044,A,IT Building\n"                     # a name that is too short
                "EMP-2045,Carla Cruz,Library\n"
                "EMP-2045,Carla Twice,Library\n"               # twice in the file
                "wilson,Wilson Edec,IT Building\n"             # an account already uses it
                ",,\n")
        result = self.accounts.roster_import(self.admin, text)
        self.assertEqual(result["added"], 2)
        self.assertEqual([s["line"] for s in result["skipped"]], [3, 4, 5, 7, 8])
        self.assertEqual([r["employee_id"] for r in self.accounts.roster_overview()], ["EMP-2045", "EMP-2042", "EMP-2041"])   # by name

    def test_import_needs_the_right_columns_and_a_sensible_size(self):
        for bad in ("", "id,name\n1,2\n", "employee_id,building\nEMP-1,Library\n"):
            with self.assertRaises(ValidationError):
                self.accounts.roster_import(self.admin, bad)
        with self.assertRaises(ValidationError):
            self.accounts.roster_import(self.admin, "employee_id,full_name,building\n" + "EMP-1,Maria Santos,IT\n" * 20000)

    def test_import_accepts_a_file_saved_by_excel(self):
        text = "\ufeffEmployee_ID, Full_Name ,BUILDING\r\nEMP-2042,Jose Reyes,Main Building\r\n"
        self.assertEqual(self.accounts.roster_import(self.admin, text)["added"], 1)

    def test_remove_from_the_roster(self):
        self.add_faculty()
        self.accounts.roster_remove(self.admin, "emp-2041")
        self.assertEqual(self.accounts.roster_overview(), [])
        with self.assertRaises(NotFoundError):
            self.accounts.roster_remove(self.admin, "EMP-2041")

    def test_a_person_with_an_account_cannot_be_removed(self):
        self.add_faculty()
        self.sign_up()
        with self.assertRaises(ConflictError):
            self.accounts.roster_remove(self.admin, "EMP-2041")

    def test_the_roster_is_saved(self):
        self.add_faculty()
        self.reload()
        self.assertEqual(len(self.accounts.roster_overview()), 1)


class FacultySignUpTests(AccountTestCase):
    def test_lookup_shows_the_name_and_building_from_the_roster(self):
        self.add_faculty()
        found = self.accounts.lookup_employee("emp-2041")
        self.assertEqual(found, {"employee_id": "EMP-2041", "full_name": "Maria Santos", "building": "IT Building"})

    def test_an_id_that_is_not_in_the_roster_cannot_sign_up(self):
        with self.assertRaises(NotFoundError) as caught:
            self.accounts.lookup_employee("EMP-9999")
        self.assertEqual(caught.exception.message, "This name is not in the faculty list. Ask your administrator.")
        with self.assertRaises(NotFoundError):
            self.sign_up("EMP-9999")

    def test_sign_up_uses_the_roster_details_and_the_employee_id_as_username(self):
        self.add_faculty()
        user = self.sign_up("emp-2041")
        self.assertEqual((user["role"], user["role_label"], user["full_name"], user["building"], user["username"]),
                         ("faculty", "Faculty", "Maria Santos", "IT Building", "EMP-2041"))
        self.assertEqual(self.accounts.login("emp-2041", GOOD)["full_name"], "Maria Santos")
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Account created")

    def test_an_id_can_only_sign_up_once(self):
        self.add_faculty()
        self.sign_up()
        with self.assertRaises(ConflictError) as caught:
            self.sign_up()
        self.assertEqual(caught.exception.message, "An account already exists for this person.")
        with self.assertRaises(ConflictError):
            self.accounts.lookup_employee("EMP-2041")

    def test_the_password_rules_apply(self):
        self.add_faculty()
        with self.assertRaises(ValidationError):
            self.accounts.register_faculty("EMP-2041", "weak", "weak")
        with self.assertRaises(ValidationError):
            self.accounts.register_faculty("EMP-2041", GOOD, "Different1")
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Not signed up yet")

    def test_the_building_comes_back_after_a_restart(self):
        self.add_faculty()
        self.sign_up()
        self.reload()
        self.assertEqual(self.accounts.get("emp-2041")["building"], "IT Building")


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
        self.sign_up()
        self.accounts.set_active(self.admin, "emp-2041", False)
        self.assertEqual(self.accounts.roster_overview()[0]["status"], "Disabled")
        with self.assertRaises(AuthError):
            self.accounts.login("EMP-2041", GOOD)
        self.accounts.set_active(self.admin, "emp-2041", True)
        self.assertEqual(self.accounts.login("EMP-2041", GOOD)["username"], "EMP-2041")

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
        staff = self.accounts.create_staff(self.admin, "Sam Staff", "sam", GOOD, GOOD)
        updated = self.accounts.change_name(staff, "  Samuel   Staff  ")
        self.assertEqual(updated["full_name"], "Samuel Staff")                     # extra spaces are cleaned
        self.assertEqual(self.accounts.get("sam")["full_name"], "Samuel Staff")
        entry = self.audit.page("account")["items"][0]
        self.assertEqual((entry["action"], entry["details"]), ("Changed name", "Sam Staff to Samuel Staff"))

    def test_the_new_name_is_kept_after_a_restart(self):
        self.accounts.change_name(self.admin, "Alice Renamed")
        self.reload()
        self.assertEqual(self.accounts.get(self.admin["key"])["full_name"], "Alice Renamed")

    def test_bad_names_and_the_same_name_are_refused(self):
        with self.assertRaises(ValidationError):
            self.accounts.change_name(self.admin, "A")
        with self.assertRaises(ValidationError):
            self.accounts.change_name(self.admin, "x" * 200)
        with self.assertRaises(ConflictError):
            self.accounts.change_name(self.admin, self.admin["full_name"])


class PasswordAndPhotoTests(AccountTestCase):
    def test_reset_password_by_the_administrator_also_lifts_a_lockout(self):
        staff = self.accounts.create_staff(self.admin, "Sam Staff", "sam", GOOD, GOOD)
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
        self.accounts.roster_add(self.admin, "EMP-2041", "Maria Santos", "IT Building")
        first = self.audit.page("account")["items"][0]
        self.assertEqual((first["action"], first["username"], first["details"]), ("Added to roster", "wilson", "Maria Santos (EMP-2041)"))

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
