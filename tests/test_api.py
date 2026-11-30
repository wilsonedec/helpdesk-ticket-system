"""Tests for the web routes: pages, login, roles, security, and the main flows."""
import io
import os
import re
import tempfile
import unittest

from backend.main import build_services
from backend.routes import create_app
from backend.services.mailer import MemoryMailer
from tests.helpers import JPEG, PNG

GOOD = "Passw0rdX"
HEADER = {"X-Requested-With": "fetch"}


class Browser:
    """A pretend browser with its own cookies. Changes carry the header our own page always sends."""

    def __init__(self, app):
        self.http = app.test_client()

    def get(self, path):
        return self.http.get(path)

    def post(self, path, data=None):
        return self.http.post(path, json=data or {}, headers=HEADER)

    def delete(self, path):
        return self.http.delete(path, headers=HEADER)

    def upload(self, path, data, name="picture.jpg"):
        return self.http.post(path, data={"file": (io.BytesIO(data), name)}, headers=HEADER,
                              content_type="multipart/form-data")


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._folder.name, "api.db")
        tickets, accounts, audit = build_services(self.db_path, iterations=1000)
        self.mailer = MemoryMailer()                       # emails are kept here, not sent
        self.app = create_app(tickets, accounts, audit, "test-secret", mailer=self.mailer)

    def tearDown(self):
        self._folder.cleanup()

    def browser(self):
        return Browser(self.app)

    def admin(self):
        """Run the first-time setup. The administrator stays logged in."""
        b = self.browser()
        response = b.post("/api/auth/setup", {"first_name": "Wilson", "last_name": "Edec", "username": "wilson",
                                              "password": GOOD, "confirm": GOOD})
        self.assertEqual(response.status_code, 201)
        return b

    def staff(self, admin, username="sam"):
        admin.post("/api/admin/staff", {"first_name": username.title(), "last_name": "Staff", "username": username,
                                        "password": GOOD, "confirm": GOOD})
        b = self.browser()
        self.assertEqual(b.post("/api/auth/login", {"username": username, "password": GOOD}).status_code, 200)
        return b

    def faculty(self, admin, employee_id="EMP-2041", name="Maria Santos", building="IT Building"):
        """Add the person to the roster, let them ask for an account with the emailed code, and approve it. Logs them in."""
        first, _, last = name.rpartition(" ")
        admin.post("/api/admin/roster", {"employee_id": employee_id, "first_name": first, "last_name": last, "building": building})
        b = self.browser()
        email = f"{employee_id.lower()}@school.edu"
        self.assertEqual(b.post("/api/auth/signup/send-code", {"email": email, "employee_id": employee_id}).status_code, 200)
        response = b.post("/api/auth/signup", {"email": email, "code": self.mailer.last_code(), "employee_id": employee_id,
                                               "password": GOOD, "confirm": GOOD})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(admin.post(f"/api/admin/accounts/{employee_id.lower()}/approve").status_code, 200)
        self.assertEqual(b.post("/api/auth/login", {"username": employee_id, "password": GOOD}).status_code, 200)
        return b

    def new_ticket(self, b, issue="No internet", reporter="Maria", building="IT Building", room="Lab 2", priority=1):
        return b.post("/api/tickets", {"issue": issue, "reporter": reporter, "building": building,
                                       "room": room, "priority": priority})


class PageAndLoginTests(ApiTestCase):
    def test_before_setup_every_page_goes_to_setup(self):
        b = self.browser()
        for path in ("/", "/login", "/register"):
            response = b.get(path)
            self.assertEqual((response.status_code, response.headers["Location"]), (302, "/setup"), path)
        self.assertEqual(b.get("/setup").status_code, 200)

    def test_after_setup_the_pages_follow_the_login_state(self):
        self.admin()
        b = self.browser()
        self.assertEqual(b.get("/").headers["Location"], "/login")
        self.assertEqual(b.get("/setup").headers["Location"], "/login")
        self.assertEqual((b.get("/login").status_code, b.get("/register").status_code), (200, 200))
        b.post("/api/auth/login", {"username": "wilson", "password": GOOD})
        self.assertEqual(b.get("/").status_code, 200)
        self.assertEqual(b.get("/login").headers["Location"], "/")

    def test_setup_makes_the_one_administrator_and_works_only_once(self):
        admin = self.admin()
        me = admin.get("/api/auth/me").get_json()["user"]
        self.assertEqual((me["username"], me["role"]), ("wilson", "admin"))
        again = self.browser().post("/api/auth/setup", {"first_name": "Hacker", "last_name": "Person", "username": "hacker",
                                                        "password": GOOD, "confirm": GOOD})
        self.assertEqual(again.status_code, 409)

    def test_login_logout(self):
        self.admin()
        b = self.browser()
        wrong = b.post("/api/auth/login", {"username": "wilson", "password": "Wrong1234"})
        self.assertEqual((wrong.status_code, wrong.get_json()["error"]), (401, "Wrong username or password."))
        self.assertEqual(b.get("/api/auth/me").status_code, 401)
        self.assertEqual(b.post("/api/auth/login", {"username": "wilson", "password": GOOD}).status_code, 200)
        self.assertEqual(b.get("/api/auth/me").status_code, 200)
        self.assertEqual(b.post("/api/auth/logout").status_code, 200)
        self.assertEqual(b.get("/api/auth/me").status_code, 401)

    def test_the_account_locks_after_too_many_wrong_passwords(self):
        self.admin()
        b = self.browser()
        for _ in range(5):
            b.post("/api/auth/login", {"username": "wilson", "password": "Wrong1234"})
        self.assertEqual(b.post("/api/auth/login", {"username": "wilson", "password": GOOD}).status_code, 429)

    def test_change_password(self):
        admin = self.admin()
        bad = admin.post("/api/auth/change-password", {"current_password": "Wrong1234", "new_password": "NewPassw0rd", "confirm": "NewPassw0rd"})
        self.assertEqual(bad.status_code, 401)
        ok = admin.post("/api/auth/change-password", {"current_password": GOOD, "new_password": "NewPassw0rd", "confirm": "NewPassw0rd"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.browser().post("/api/auth/login", {"username": "wilson", "password": "NewPassw0rd"}).status_code, 200)


    def test_the_name_can_be_edited_with_a_first_and_a_last_name(self):
        admin = self.admin()
        done = admin.post("/api/auth/name", {"first_name": "Wilson Mark", "last_name": "Edec"})
        self.assertEqual((done.status_code, done.get_json()["user"]["full_name"]), (200, "Wilson Mark Edec"))
        self.assertEqual(admin.get("/api/auth/me").get_json()["user"]["first_name"], "Wilson Mark")
        self.assertEqual(admin.post("/api/auth/name", {"first_name": "Wilson"}).status_code, 400)
        self.assertEqual(admin.post("/api/auth/name", {"full_name": "Old Style"}).status_code, 400)       # the one-box version is gone

    def test_setup_needs_a_first_name_and_a_last_name(self):
        bad = self.browser().post("/api/auth/setup", {"first_name": "Wilson", "username": "wilson", "password": GOOD, "confirm": GOOD})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("last name", bad.get_json()["error"])


class SignUpTests(ApiTestCase):
    def roster_person(self, admin, employee_id="2026-0001", first="Maria", last="Santos", email=""):
        response = admin.post("/api/admin/roster", {"employee_id": employee_id, "first_name": first,
                                                    "last_name": last, "building": "IT Building", "email": email})
        self.assertEqual(response.status_code, 201)

    def ask_for_code(self, guest, email="maria@gmail.com", employee_id="2026-0001"):
        response = guest.post("/api/auth/signup/send-code", {"email": email, "employee_id": employee_id})
        self.assertEqual(response.status_code, 200)
        return self.mailer.last_code()

    def signup(self, guest, code, employee_id="2026-0001", email="maria@gmail.com", password=GOOD):
        return guest.post("/api/auth/signup", {"email": email, "code": code, "employee_id": employee_id,
                                               "password": password, "confirm": password})

    def test_typing_the_employee_id_fills_in_the_name(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        found = guest.get("/api/auth/signup/lookup?employee_id=2026-0001")
        self.assertEqual(found.status_code, 200)
        person = found.get_json()
        self.assertEqual((person["first_name"], person["last_name"], person["building"]),
                         ("Maria", "Santos", "IT Building"))
        self.assertNotIn("email", person)                                  # nothing private is given away
        missing = guest.get("/api/auth/signup/lookup?employee_id=2026-9999")
        self.assertEqual((missing.status_code, missing.get_json()["error"]), (404, "This employee ID is not in the faculty list. Ask your administrator."))
        self.assertEqual(guest.get("/api/auth/signup/lookup").status_code, 404)

    def test_the_lookup_is_limited_so_nobody_can_try_every_id(self):
        self.admin()
        guest = self.browser()
        codes = [guest.get(f"/api/auth/signup/lookup?employee_id=2026-{n:04d}").status_code for n in range(25)]
        self.assertEqual(codes[:20], [404] * 20)
        self.assertEqual(codes[20:], [429] * 5)

    def test_faculty_sign_up_with_an_emailed_code_and_the_administrator_approves(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        code = self.ask_for_code(guest)
        message = self.mailer.sent[-1]
        self.assertEqual(message["to"], "maria@gmail.com")
        self.assertIn("Maria Santos", message["body"])                  # the email greets the person by name
        self.assertIn(code, message["html"])
        response = self.signup(guest, code)
        self.assertEqual((response.status_code, response.get_json()["user"]["role"], response.get_json()["pending"]), (201, "faculty", True))
        self.assertEqual(self.mailer.sent[-1]["subject"], "We received your CMDI Helpdesk account request")
        self.assertEqual(guest.get("/api/auth/me").status_code, 401)            # signing up does not log you in
        refused = guest.post("/api/auth/login", {"username": "2026-0001", "password": GOOD})
        self.assertEqual(refused.status_code, 401)
        self.assertIn("waiting for the administrator", refused.get_json()["error"])
        self.assertEqual(admin.get("/api/admin/pending-count").get_json(), {"count": 1})
        self.assertEqual(admin.get("/api/admin/roster").get_json()[0]["status"], "Waiting for approval")
        approved = admin.post("/api/admin/accounts/2026-0001/approve").get_json()
        self.assertEqual((approved["user"]["approved"], approved["emailed"]), (True, True))
        self.assertEqual(self.mailer.sent[-1]["to"], "maria@gmail.com")
        self.assertEqual(self.mailer.sent[-1]["subject"], "Your CMDI Helpdesk account is ready")
        self.assertIn("2026-0001", self.mailer.sent[-1]["body"])
        self.assertEqual(admin.get("/api/admin/pending-count").get_json(), {"count": 0})
        self.assertEqual(guest.post("/api/auth/login", {"username": "2026-0001", "password": GOOD}).status_code, 200)
        self.assertEqual(self.browser().post("/api/auth/login", {"username": "Maria@Gmail.com", "password": GOOD}).status_code, 200)
        self.assertEqual(guest.get("/api/auth/signup/lookup?employee_id=2026-0001").status_code, 409)     # taken now

    def test_the_person_can_correct_their_name_when_signing_up(self):
        admin = self.admin()
        self.roster_person(admin, first="Maria", last="Sanots")                    # a typing mistake of the administrator
        guest = self.browser()
        code = self.ask_for_code(guest)
        response = guest.post("/api/auth/signup", {"email": "maria@gmail.com", "code": code, "employee_id": "2026-0001",
                                                   "first_name": "Maria", "last_name": "Santos", "password": GOOD, "confirm": GOOD})
        self.assertEqual((response.status_code, response.get_json()["user"]["full_name"]), (201, "Maria Santos"))
        self.assertEqual(admin.get("/api/admin/roster").get_json()[0]["full_name"], "Maria Santos")        # the administrator sees it
        admin.post("/api/admin/accounts/2026-0001/approve")
        self.assertEqual(admin.get("/api/admin/roster").get_json()[0]["last_name"], "Santos")
        bad = self.browser().post("/api/auth/signup", {"email": "x@gmail.com", "code": "123456", "employee_id": "2026-0001",
                                                       "first_name": "M4", "last_name": "S", "password": GOOD, "confirm": GOOD})
        self.assertEqual(bad.status_code, 409)                                                             # taken already

    def test_a_waiting_account_cannot_use_a_session_it_already_has(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        self.signup(guest, self.ask_for_code(guest))
        self.assertEqual(guest.get("/api/summary").status_code, 401)

    def test_the_administrator_can_reject_a_request(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        self.signup(guest, self.ask_for_code(guest))
        rejected = admin.post("/api/admin/accounts/2026-0001/reject").get_json()
        self.assertEqual(rejected["emailed"], True)
        self.assertEqual(self.mailer.sent[-1]["subject"], "About your CMDI Helpdesk account request")
        self.assertEqual(admin.get("/api/admin/pending-count").get_json(), {"count": 0})
        self.assertEqual(admin.post("/api/admin/accounts/2026-0001/reject").status_code, 404)
        self.assertEqual(guest.post("/api/auth/login", {"username": "2026-0001", "password": GOOD}).status_code, 401)

    def test_a_problem_with_the_email_does_not_undo_the_approval(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        self.signup(guest, self.ask_for_code(guest))
        from backend.errors import ServiceError
        self.mailer.send = lambda *args, **kwargs: (_ for _ in ()).throw(ServiceError("Gmail is not set up."))
        approved = admin.post("/api/admin/accounts/2026-0001/approve").get_json()
        self.assertEqual((approved["user"]["approved"], approved["emailed"], approved["email_problem"]), (True, False, "Gmail is not set up."))

    def test_only_the_administrator_can_approve(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        self.signup(guest, self.ask_for_code(guest))
        staff = self.staff(admin)
        for path in ("/api/admin/accounts/2026-0001/approve", "/api/admin/accounts/2026-0001/reject"):
            self.assertEqual(staff.post(path).status_code, 403)
            self.assertEqual(guest.post(path).status_code, 401)
        self.assertEqual(staff.get("/api/admin/pending-count").status_code, 403)

    def test_a_wrong_code_a_stranger_and_a_wrong_email_are_refused(self):
        admin = self.admin()
        self.roster_person(admin)
        self.roster_person(admin, "2026-0002", "Pedro", "Reyes", "pedro@school.edu")
        guest = self.browser()
        code = self.ask_for_code(guest)
        wrong = self.signup(guest, "000000" if code != "000000" else "111111")
        self.assertEqual(wrong.status_code, 400)
        stranger = self.signup(guest, code, employee_id="2026-9999")
        self.assertEqual((stranger.status_code, stranger.get_json()["error"]), (404, "This employee ID is not in the faculty list. Ask your administrator."))
        other = self.signup(guest, code, employee_id="2026-0002")
        self.assertEqual(other.status_code, 400)                                  # pedro has another email in the roster
        weak = self.signup(guest, code, password="weak")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("Password needs", weak.get_json()["error"])
        good = self.signup(guest, code)
        self.assertEqual(good.status_code, 201)            # the mistakes above did not use up the code

    def test_a_code_is_not_sent_for_an_id_that_is_not_in_the_roster_or_has_another_email(self):
        admin = self.admin()
        self.roster_person(admin, email="maria@school.edu")
        guest = self.browser()
        nobody = guest.post("/api/auth/signup/send-code", {"email": "x@gmail.com", "employee_id": "2026-9999"})
        self.assertEqual(nobody.status_code, 404)
        other_email = guest.post("/api/auth/signup/send-code", {"email": "x@gmail.com", "employee_id": "2026-0001"})
        self.assertEqual(other_email.status_code, 400)
        self.assertEqual(self.mailer.sent, [])

    def test_an_email_and_an_id_can_only_be_used_once(self):
        admin = self.admin()
        self.roster_person(admin)
        self.roster_person(admin, "2026-0002", "Pedro", "Reyes")
        self.faculty(admin, "EMP-1", "Ana Cruz", "Library")                       # signs up with emp-1@school.edu
        guest = self.browser()
        used = guest.post("/api/auth/signup/send-code", {"email": "emp-1@school.edu", "employee_id": "2026-0002"})
        self.assertEqual((used.status_code, used.get_json()["error"]), (409, "An account already uses this email address."))
        again = guest.post("/api/auth/signup/send-code", {"email": "new@school.edu", "employee_id": "EMP-1"})
        self.assertEqual((again.status_code, again.get_json()["error"]), (409, "An account already exists for this person."))
        bad = guest.post("/api/auth/signup/send-code", {"email": "not-an-email", "employee_id": "2026-0002"})
        self.assertEqual(bad.status_code, 400)

    def test_codes_cannot_be_asked_again_at_once(self):
        admin = self.admin()
        self.roster_person(admin)
        guest = self.browser()
        self.assertEqual(guest.post("/api/auth/signup/send-code", {"email": "a@gmail.com", "employee_id": "2026-0001"}).status_code, 200)
        again = guest.post("/api/auth/signup/send-code", {"email": "a@gmail.com", "employee_id": "2026-0001"})
        self.assertEqual(again.status_code, 429)
        self.assertEqual(len(self.mailer.sent), 1)


class ForgotPasswordTests(ApiTestCase):
    def test_reset_with_the_emailed_code(self):
        admin = self.admin()
        self.faculty(admin, "EMP-7", "Gina Lim", "Library")
        guest = self.browser()
        reply = guest.post("/api/auth/forgot/send-code", {"email": "emp-7@school.edu"})
        self.assertEqual(reply.status_code, 200)
        code = self.mailer.last_code()
        weak = guest.post("/api/auth/forgot/reset", {"email": "emp-7@school.edu", "code": code, "password": "weak", "confirm": "weak"})
        self.assertEqual(weak.status_code, 400)
        done = guest.post("/api/auth/forgot/reset", {"email": "emp-7@school.edu", "code": code, "password": "NewPassw0rd", "confirm": "NewPassw0rd"})
        self.assertEqual(done.status_code, 200)
        self.assertEqual(self.browser().post("/api/auth/login", {"username": "EMP-7", "password": GOOD}).status_code, 401)
        self.assertEqual(self.browser().post("/api/auth/login", {"username": "EMP-7", "password": "NewPassw0rd"}).status_code, 200)
        reuse = guest.post("/api/auth/forgot/reset", {"email": "emp-7@school.edu", "code": code, "password": "Another1Pass", "confirm": "Another1Pass"})
        self.assertEqual(reuse.status_code, 400)                                  # a code works only once

    def test_the_answer_is_the_same_for_an_unknown_email(self):
        self.admin()
        guest = self.browser()
        reply = guest.post("/api/auth/forgot/send-code", {"email": "nobody@gmail.com"})
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(self.mailer.sent, [])                                    # but nothing was sent
        self.assertEqual(guest.post("/api/auth/forgot/reset", {"email": "nobody@gmail.com", "code": "123456", "password": GOOD, "confirm": GOOD}).status_code, 400)

    def test_staff_with_an_email_can_reset_too(self):
        admin = self.admin()
        admin.post("/api/admin/staff", {"first_name": "Sam", "last_name": "Staff", "username": "sam", "password": GOOD, "confirm": GOOD, "email": "sam@gmail.com"})
        guest = self.browser()
        guest.post("/api/auth/forgot/send-code", {"email": "sam@gmail.com"})
        done = guest.post("/api/auth/forgot/reset", {"email": "sam@gmail.com", "code": self.mailer.last_code(), "password": "NewPassw0rd", "confirm": "NewPassw0rd"})
        self.assertEqual(done.status_code, 200)
        self.assertEqual(guest.post("/api/auth/login", {"username": "sam@gmail.com", "password": "NewPassw0rd"}).status_code, 200)

    def test_the_administrator_can_set_an_email_and_send_a_test(self):
        admin = self.admin()
        self.staff(admin, "sam")
        done = admin.post("/api/admin/accounts/sam/email", {"email": "Sam@Gmail.com"})
        self.assertEqual(done.get_json()["user"]["email"], "sam@gmail.com")
        self.assertEqual(admin.post("/api/admin/accounts/wilson/email", {"email": "sam@gmail.com"}).status_code, 409)
        self.assertEqual(admin.get("/api/admin/mail").get_json()["ready"], True)
        self.assertEqual(admin.post("/api/admin/mail/test", {"email": "sam@gmail.com"}).status_code, 200)
        self.assertEqual(self.mailer.sent[-1]["subject"], "Helpdesk test email")

    def test_the_cmdi_list_can_be_loaded_once_and_keeps_the_accents(self):
        admin = self.admin()
        first = admin.post("/api/admin/roster/cmdi").get_json()
        self.assertEqual((first["added"], first["skipped"]), (15, []))
        rows = admin.get("/api/admin/roster").get_json()
        names = [r["full_name"] for r in rows]
        self.assertIn("Jerome Biñas", names)
        self.assertIn("Pilar Fandiño", names)
        self.assertTrue(all(r["employee_id"].startswith("2026-") for r in rows))               # every person has an employee ID
        self.assertTrue(all(r["first_name"] and r["last_name"] for r in rows))
        second = admin.post("/api/admin/roster/cmdi").get_json()
        self.assertEqual((second["added"], len(second["skipped"])), (0, 15))      # nobody is added twice


class SecurityTests(ApiTestCase):
    def test_changes_without_the_page_header_are_refused(self):
        admin = self.admin()
        response = admin.http.post("/api/tickets", json={"issue": "x"})
        self.assertEqual(response.status_code, 403)

    def test_data_routes_need_a_login(self):
        self.admin()
        b = self.browser()
        for path in ("/api/summary", "/api/tickets", "/api/search?q=x", "/api/hourly", "/api/admin/roster",
                     "/api/notifications?since=2000-01-01T00:00:00", "/api/tickets/T-1001/picture"):
            self.assertEqual(b.get(path).status_code, 401, path)
        self.assertEqual(self.new_ticket(b).status_code, 401)

    def test_responses_are_not_cached_but_pictures_may_be(self):
        admin = self.admin()
        self.assertEqual(admin.get("/api/summary").headers["Cache-Control"], "no-store")
        self.assertEqual(admin.get("/").headers["Cache-Control"], "no-store")
        admin.upload("/api/auth/photo", JPEG)
        self.assertIn("max-age", admin.get("/api/users/wilson/photo").headers["Cache-Control"])

    def test_a_disabled_account_is_logged_out_immediately(self):
        admin = self.admin()
        staff = self.staff(admin)
        self.assertEqual(staff.get("/api/summary").status_code, 200)
        admin.post("/api/admin/accounts/sam/active", {"active": False})
        self.assertEqual(staff.get("/api/summary").status_code, 401)

    def test_a_file_that_is_too_big_is_refused_with_a_clear_message(self):
        admin = self.admin()
        response = admin.upload("/api/auth/photo", JPEG + b"0" * (4 * 1024 * 1024))
        self.assertEqual((response.status_code, "too big" in response.get_json()["error"]), (413, True))


class RoleTests(ApiTestCase):
    STAFF_POST = ["/api/process-next", "/api/undo", "/api/redo", "/api/tickets/T-1001/resolve", "/api/tickets/T-1001/reopen",
                  "/api/tickets/T-1001/assign", "/api/tickets/T-1001/priority", "/api/tickets/T-1001/notes"]
    STAFF_GET = ["/api/hourly", "/api/activity", "/api/export", "/api/buildings"]
    ADMIN_GET = ["/api/admin/staff", "/api/admin/roster", "/api/admin/audit", "/api/admin/audit/export",
                 "/api/admin/inside"]
    ADMIN_POST = ["/api/admin/staff", "/api/admin/roster", "/api/admin/roster/import", "/api/admin/seed",
                  "/api/admin/benchmark", "/api/admin/reset", "/api/admin/cleanup",
                  "/api/admin/accounts/wilson/active", "/api/admin/accounts/wilson/password"]

    def test_faculty_cannot_handle_tickets_or_use_admin_pages(self):
        admin = self.admin()
        faculty = self.faculty(admin)
        for path in self.STAFF_POST + self.ADMIN_POST:
            self.assertEqual(faculty.post(path).status_code, 403, path)
        for path in self.STAFF_GET + self.ADMIN_GET:
            self.assertEqual(faculty.get(path).status_code, 403, path)
        self.assertEqual(faculty.delete("/api/admin/roster/EMP-2041").status_code, 403)

    def test_staff_cannot_use_admin_pages(self):
        admin = self.admin()
        staff = self.staff(admin)
        for path in self.ADMIN_POST:
            self.assertEqual(staff.post(path).status_code, 403, path)
        for path in self.ADMIN_GET:
            self.assertEqual(staff.get(path).status_code, 403, path)
        for path in self.STAFF_GET:
            self.assertEqual(staff.get(path).status_code, 200, path)

    def test_faculty_see_only_their_own_tickets_and_pictures(self):
        admin = self.admin()
        ana = self.faculty(admin, "EMP-1", "Ana Cruz", "Library")
        ben = self.faculty(admin, "EMP-2", "Ben Reyes", "Clinic")
        mine = self.new_ticket(ana, "Ana's printer", "ignored", "ignored", "Room 1", 3).get_json()
        self.new_ticket(ben, "Ben's projector", "ignored", "ignored", "Room 2", 2)
        self.assertEqual((mine["reporter"], mine["building"]), ("Ana Cruz", "Library"))
        self.assertEqual(ana.get("/api/tickets?status=waiting").get_json()["total"], 1)
        self.assertEqual(ana.get(f"/api/tickets/{mine['id']}").status_code, 200)
        self.assertEqual(ben.get(f"/api/tickets/{mine['id']}").status_code, 404)
        ana.upload(f"/api/tickets/{mine['id']}/picture", JPEG)
        self.assertEqual(ben.get(f"/api/tickets/{mine['id']}/picture").status_code, 404)
        self.assertEqual(ben.upload(f"/api/tickets/{mine['id']}/picture", PNG).status_code, 404)
        self.assertEqual(admin.get("/api/tickets?status=waiting").get_json()["total"], 2)
        self.assertEqual(ana.get("/api/search?q=projector").get_json()["total"], 0)


class TicketFlowTests(ApiTestCase):
    def test_add_process_resolve_reopen_priority_assign_undo(self):
        admin = self.admin()
        staff = self.staff(admin)
        self.new_ticket(staff, "Low one", priority=4)
        urgent = self.new_ticket(staff, "Server down", building="Main Building", room="Registrar", priority=1).get_json()
        self.assertEqual((urgent["building"], urgent["room"]), ("Main Building", "Registrar"))

        done = staff.post("/api/process-next").get_json()
        self.assertEqual((done["id"], done["status"], done["handled_by"]), (urgent["id"], "In progress", "Sam Staff"))
        self.assertEqual(staff.post(f"/api/tickets/{urgent['id']}/resolve").get_json()["status"], "Resolved")
        self.assertEqual(staff.post(f"/api/tickets/{urgent['id']}/resolve").status_code, 409)
        self.assertEqual(staff.post(f"/api/tickets/{urgent['id']}/reopen").get_json()["status"], "Waiting")
        self.assertEqual(staff.post("/api/tickets/T-1001/priority", {"priority": 1}).get_json()["priority_label"], "Urgent")
        self.assertEqual(staff.post("/api/tickets/T-1001/assign").get_json()["handled_by"], "Sam Staff")

        for _ in range(3):                       # takes back the assign, the priority change and the reopen
            self.assertEqual(staff.post("/api/undo").status_code, 200)
        first = staff.get("/api/tickets/T-1001").get_json()
        self.assertEqual((first["handled_by"], first["priority_label"]), ("", "Low"))
        summary = staff.get("/api/summary").get_json()
        self.assertEqual((summary["waiting"], summary["resolved"]), (1, 1))

    def test_clear_errors(self):
        admin = self.admin()
        self.assertEqual(admin.post("/api/process-next").status_code, 404)
        self.assertEqual(admin.post("/api/undo").status_code, 409)
        self.assertEqual(admin.post("/api/redo").status_code, 409)
        self.assertEqual(admin.delete("/api/admin/samples").status_code, 409)
        bad = self.new_ticket(admin, issue="")
        self.assertEqual((bad.status_code, "Describe the problem" in bad.get_json()["error"]), (400, True))
        self.assertEqual(self.new_ticket(admin, room="").status_code, 400)
        self.assertEqual(admin.get("/api/tickets/T-9999").status_code, 404)
        self.assertEqual(admin.get("/api/tickets?status=nope").status_code, 400)
        self.assertEqual(admin.get("/api/tickets?priority=9").status_code, 400)
        self.assertEqual(admin.get("/api/tickets?page=abc").status_code, 200)
        self.assertEqual(admin.post("/api/tickets").status_code, 400)

    def test_search_filters_and_buildings(self):
        admin = self.admin()
        self.new_ticket(admin, "Projector shows no image", building="Science Building", room="Room 305", priority=2)
        self.new_ticket(admin, "Mouse broken", building="Library", room="Front Desk", priority=4)
        self.assertEqual(admin.get("/api/search?q=projector").get_json()["mode"], "keyword")
        self.assertEqual(admin.get("/api/search?q=T-1002").get_json()["mode"], "id")
        self.assertEqual(admin.get("/api/search?q=305").get_json()["total"], 1)
        self.assertEqual(admin.get("/api/search?q=").status_code, 400)
        self.assertEqual(admin.get("/api/tickets?status=waiting&priority=4").get_json()["total"], 1)
        self.assertEqual(admin.get("/api/tickets?status=waiting&building=Library").get_json()["total"], 1)
        self.assertEqual([b["name"] for b in admin.get("/api/buildings").get_json()], ["Library", "Science Building"])

    def test_notes(self):
        admin = self.admin()
        self.new_ticket(admin)
        added = admin.post("/api/tickets/T-1001/notes", {"text": "Restarted the router."})
        self.assertEqual((added.status_code, added.get_json()["author"]), (201, "Wilson Edec"))
        self.assertEqual(admin.get("/api/tickets/T-1001").get_json()["notes"][0]["text"], "Restarted the router.")
        self.assertEqual(admin.post("/api/tickets/T-1001/notes", {"text": " "}).status_code, 400)

    def test_ticket_pictures(self):
        admin = self.admin()
        faculty = self.faculty(admin)
        ticket = self.new_ticket(faculty, "Projector", room="Room 305", priority=2).get_json()
        url = f"/api/tickets/{ticket['id']}/picture"
        self.assertEqual(faculty.get(url).status_code, 404)
        saved = faculty.upload(url, JPEG).get_json()
        self.assertTrue(saved["has_picture"])
        shown = faculty.get(url)
        self.assertEqual((shown.status_code, shown.mimetype), (200, "image/jpeg"))
        self.assertEqual(admin.get(url).status_code, 200)                        # staff can see it too
        self.assertEqual(faculty.upload(url, b"not a picture").status_code, 400)
        self.assertEqual(faculty.upload(url, PNG).status_code, 200)
        self.assertEqual(faculty.get(url).mimetype, "image/png")
        folder = os.path.join(self._folder.name, "uploads", "tickets")
        self.assertEqual(len(os.listdir(folder)), 1)
        self.assertEqual(faculty.delete(url).status_code, 200)
        self.assertEqual((faculty.delete(url).status_code, os.listdir(folder)), (409, []))

    def test_activity_notifications_and_exports(self):
        admin = self.admin()
        staff = self.staff(admin)
        faculty = self.faculty(admin)
        self.new_ticket(faculty, "Server down", room="Lab 2", priority=1)
        feed = staff.get("/api/activity?limit=5").get_json()
        self.assertEqual((feed["items"][0]["action"], feed["has_more"]), ("Added ticket", False))
        self.assertEqual(staff.get("/api/activity?before_id=1").get_json()["items"], [])
        note = staff.get("/api/notifications").get_json()
        self.assertEqual((len(note["items"]), note["items"][0]["ticket_id"]), (1, "T-1001"))

        csv_export = staff.get("/api/export")
        self.assertEqual(csv_export.mimetype, "text/csv")
        self.assertIn("Server down", csv_export.get_data(as_text=True))
        pdf_export = staff.get("/api/export?format=pdf")
        self.assertEqual(pdf_export.mimetype, "application/pdf")
        self.assertTrue(pdf_export.get_data().startswith(b"%PDF"))
        self.assertIn("attachment", pdf_export.headers["Content-Disposition"])

    def test_summary_and_hourly(self):
        admin = self.admin()
        self.new_ticket(admin, "Server down")
        summary = admin.get("/api/summary").get_json()
        self.assertEqual((summary["waiting"], summary["next_up"]["id"], summary["can_undo"]), (1, "T-1001", True))
        self.assertEqual(admin.get("/api/hourly").get_json()["today_total"], 1)


class AdminTests(ApiTestCase):
    def test_staff_accounts(self):
        admin = self.admin()
        created = admin.post("/api/admin/staff", {"first_name": "Sam", "last_name": "Staff", "username": "sam", "password": GOOD, "confirm": GOOD})
        self.assertEqual((created.status_code, created.get_json()["user"]["role"]), (201, "staff"))
        self.assertEqual([u["username"] for u in admin.get("/api/admin/staff").get_json()], ["wilson", "sam"])
        sneaky = admin.post("/api/admin/staff", {"first_name": "Second", "last_name": "Admin", "username": "second", "password": GOOD,
                                                 "confirm": GOOD, "role": "admin"})
        self.assertEqual(sneaky.get_json()["user"]["role"], "staff")             # a role cannot be chosen: only IT staff
        self.assertEqual(admin.post("/api/admin/accounts/wilson/active", {"active": False}).status_code, 403)
        self.assertEqual(admin.post("/api/admin/accounts/ghost/active", {"active": False}).status_code, 404)
        reset = admin.post("/api/admin/accounts/sam/password", {"password": "NewPassw0rd", "confirm": "NewPassw0rd"})
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(self.browser().post("/api/auth/login", {"username": "sam", "password": "NewPassw0rd"}).status_code, 200)

    def test_the_roster(self):
        admin = self.admin()
        self.assertEqual(admin.post("/api/admin/roster", {"employee_id": "EMP-1", "first_name": "Ana", "last_name": "Cruz", "building": "Library"}).status_code, 201)
        self.assertEqual(admin.post("/api/admin/roster", {"employee_id": "EMP-1", "first_name": "Ana", "last_name": "Cruz", "building": "Library"}).status_code, 409)
        self.assertEqual(admin.post("/api/admin/roster", {"employee_id": "x", "first_name": "Ana", "last_name": "Cruz", "building": "Library"}).status_code, 400)
        imported = admin.post("/api/admin/roster/import", {"csv": "employee_id,first_name,last_name,building\nEMP-2,Ben,Reyes,Clinic\nEMP-1,Dup,Dup,Clinic\n"}).get_json()
        self.assertEqual((imported["added"], imported["skipped"][0]["line"]), (1, 3))
        self.assertEqual(admin.post("/api/admin/roster/import", {"csv": "nonsense"}).status_code, 400)
        self.assertEqual([r["status"] for r in admin.get("/api/admin/roster").get_json()], ["Not signed up yet"] * 2)
        self.faculty(admin, "EMP-3", "Carla Lopez", "Main Building")
        self.assertEqual(admin.delete("/api/admin/roster/EMP-3").status_code, 409)
        self.assertEqual(admin.delete("/api/admin/roster/EMP-2").status_code, 200)
        self.assertEqual(admin.delete("/api/admin/roster/EMP-2").status_code, 404)

    def test_audit_trail_page_and_exports(self):
        admin = self.admin()
        self.new_ticket(admin, "Server down")
        everything = admin.get("/api/admin/audit?page=1&category=all").get_json()
        tickets_only = admin.get("/api/admin/audit?category=ticket").get_json()
        accounts_only = admin.get("/api/admin/audit?category=account").get_json()
        self.assertEqual(everything["total"], tickets_only["total"] + accounts_only["total"])
        self.assertEqual(tickets_only["items"][0]["action"], "Added ticket")
        csv_text = admin.get("/api/admin/audit/export?category=account").get_data(as_text=True)
        self.assertIn("Setup complete", csv_text)
        self.assertNotIn("Added ticket", csv_text)
        pdf = admin.get("/api/admin/audit/export?format=pdf")
        self.assertEqual((pdf.mimetype, pdf.get_data()[:5]), ("application/pdf", b"%PDF-"))

    def test_tools(self):
        admin = self.admin()
        self.assertEqual(admin.post("/api/admin/seed", {"count": 200}).status_code, 201)
        self.assertEqual(admin.get("/api/summary").get_json()["waiting"], 200)
        self.assertEqual(admin.get("/api/admin/inside").get_json()["heap_size"], 200)
        self.assertEqual(len(admin.post("/api/admin/benchmark").get_json()), 3)
        self.assertEqual(admin.post("/api/admin/cleanup").get_json(), {"removed_pictures": 0})
        self.assertEqual(admin.post("/api/admin/seed", {"count": 0}).status_code, 400)
        self.assertEqual(admin.post("/api/admin/reset").status_code, 200)
        self.assertEqual(admin.get("/api/summary").get_json()["total"], 0)

    def test_profile_photos(self):
        admin = self.admin()
        faculty = self.faculty(admin)
        self.assertEqual(admin.get("/api/users/emp-2041/photo").status_code, 404)
        me = faculty.upload("/api/auth/photo", PNG).get_json()["user"]
        self.assertTrue(me["has_photo"])
        shown = admin.get("/api/users/emp-2041/photo")
        self.assertEqual((shown.status_code, shown.mimetype), (200, "image/png"))
        self.assertEqual(faculty.upload("/api/auth/photo", b"text").status_code, 400)
        self.assertFalse(faculty.delete("/api/auth/photo").get_json()["user"]["has_photo"])
        self.assertEqual(self.browser().get("/api/users/emp-2041/photo").status_code, 401)


class PageFilesTests(ApiTestCase):
    """Every CSS and JavaScript file named in the HTML pages must really be served (this catches a wrong file name)."""

    def test_every_linked_file_exists(self):
        admin = self.admin()
        guest = self.browser()
        for browser, path in ((admin, "/"), (guest, "/login"), (guest, "/register")):
            html = browser.get(path).get_data(as_text=True)
            for link in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
                self.assertEqual(browser.get(link).status_code, 200, f"{path} links to {link}")

    def test_the_setup_page_files_exist(self):
        browser = self.browser()
        html = browser.get("/setup").get_data(as_text=True)
        for link in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
            self.assertEqual(browser.get(link).status_code, 200, link)

    def test_all_four_pages_render(self):
        admin = self.admin()
        self.assertIn("Helpdesk Ticket System", admin.get("/").get_data(as_text=True))
        guest = self.browser()
        self.assertIn("Welcome back", guest.get("/login").get_data(as_text=True))
        self.assertIn("Create your account", guest.get("/register").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
