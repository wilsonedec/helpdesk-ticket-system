"""Hosting settings: where the database lives, and the HTTPS-only login cookie."""
import os
import tempfile
import unittest
from unittest import mock

from backend.settings import default_db_path, use_https
from backend.routes import create_app
from tests.helpers import STAFF, ServiceTestCase


class HostingTests(ServiceTestCase):
    def test_database_path_is_the_project_folder_by_default(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("HELPDESK_DATA_DIR", None)
            self.assertTrue(default_db_path().endswith(os.path.join("database", "helpdesk.db")))

    def test_database_path_follows_the_data_folder_setting(self):
        folder = tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {"HELPDESK_DATA_DIR": folder}):
            self.assertEqual(default_db_path(), os.path.join(folder, "helpdesk.db"))

    def test_https_cookie_is_off_by_default_and_on_when_hosted(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("HELPDESK_HTTPS", None)
            self.assertFalse(use_https())
            self.assertFalse(create_app(self.tickets, self.accounts, self.audit, "k").config["SESSION_COOKIE_SECURE"])
        with mock.patch.dict(os.environ, {"HELPDESK_HTTPS": "1"}):
            self.assertTrue(create_app(self.tickets, self.accounts, self.audit, "k").config["SESSION_COOKIE_SECURE"])



class BuildingListTests(ServiceTestCase):
    def test_first_start_copies_the_sample_list_and_never_overwrites_it(self):
        path = os.path.join(self.folder, "buildings.txt")
        self.assertTrue(os.path.exists(path))                       # build_services made it
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# my list\nOnly Building\n\nonly building\nSecond   Building\n")
        self.reload()                                               # a restart must keep my edits
        self.assertEqual(self.tickets.preset_buildings(), ["Only Building", "Second Building"])

    def test_buildings_already_used_by_tickets_are_added_to_the_end(self):
        with open(os.path.join(self.folder, "buildings.txt"), "w", encoding="utf-8") as handle:
            handle.write("Alpha\nBeta\n")
        self.tickets.add_ticket(STAFF, "issue", "someone", "Zeta Hall", "R1", 3)
        self.assertEqual(self.tickets.preset_buildings(), ["Alpha", "Beta", "Zeta Hall"])

    def test_missing_file_gives_an_empty_list(self):
        os.remove(os.path.join(self.folder, "buildings.txt"))
        self.assertEqual(self.tickets.preset_buildings(), [])

    def test_the_sample_list_has_buildings(self):
        self.assertGreaterEqual(len(self.tickets.preset_buildings()), 5)


class HourlyChartTests(ServiceTestCase):
    def test_a_ticket_before_7_am_is_still_shown(self):
        ticket = self.tickets.add_ticket(STAFF, "early", "x", "IT Building", "R1", 3)
        today = ticket["created_at"][:10]
        self.tickets.store.tickets.get(ticket["id"])["created_at"] = today + "T05:30:00"
        data = self.tickets.hourly_today()
        hours = [h["hour"] for h in data["hours"]]
        self.assertEqual(hours[0], 5)
        self.assertEqual(data["today_total"], 1)
        self.assertEqual(data["busiest"], "5 AM")

    def test_the_normal_window_is_7_am_to_6_pm(self):
        data = self.tickets.hourly_today()
        self.assertEqual([h["hour"] for h in data["hours"]][0], 7)
        self.assertEqual([h["hour"] for h in data["hours"]][-1], 18)


class PulseTests(ServiceTestCase):
    def test_the_pulse_number_goes_up_when_something_changes(self):
        app = create_app(self.tickets, self.accounts, self.audit, "key")
        client = app.test_client()
        header = {"X-Requested-With": "fetch"}
        self.assertEqual(client.get("/api/pulse").status_code, 401)            # must be logged in
        password = "Str0ng!Pass#1"
        client.post("/api/auth/setup", json={"first_name": "Ann", "last_name": "Admin", "username": "ann", "password": password, "confirm": password}, headers=header)
        first = client.get("/api/pulse").get_json()["version"]
        self.assertEqual(client.get("/api/pulse").get_json()["version"], first)  # nothing changed
        client.post("/api/tickets", json={"issue": "x", "reporter": "y", "building": "IT Building", "room": "R", "priority": 3}, headers=header)
        self.assertGreater(client.get("/api/pulse").get_json()["version"], first)
        presets = client.get("/api/building-presets").get_json()["buildings"]
        self.assertIn("IT Building", presets)


class TimezoneTests(unittest.TestCase):
    def test_the_timezone_setting_changes_the_clock(self):
        import time
        from backend.settings import apply_timezone
        if not hasattr(time, "tzset"):
            self.skipTest("this computer cannot switch time zones")
        old = os.environ.get("TZ")
        try:
            with mock.patch.dict(os.environ, {"HELPDESK_TIMEZONE": "Asia/Manila"}):
                apply_timezone()
                self.assertEqual(time.timezone, -8 * 3600)
            with mock.patch.dict(os.environ, {"HELPDESK_TIMEZONE": "UTC"}):
                apply_timezone()
                self.assertEqual(time.timezone, 0)
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old
            time.tzset()


if __name__ == "__main__":
    unittest.main()
