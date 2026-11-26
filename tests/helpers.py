"""Shared test helpers: fake logged-in people, sample pictures, and a ready-made set of services on a temporary database."""
import os
import tempfile
import unittest

from backend.main import build_services

# The first bytes of real picture files. That is all the program looks at to know what kind of file it is.
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 64


def person(key, role, name=None, building=""):
    """The same small dictionary the routes pass to the services as `actor`."""
    return {"username": key, "key": key, "full_name": name or key.title(), "role": role, "building": building}


ADMIN = person("admin", "admin", "Alice Admin")
STAFF = person("staff1", "staff", "Sam Staff")
STAFF2 = person("staff2", "staff", "Sue Staff")
FACULTY = person("emp-1001", "faculty", "Uma Faculty", "IT Building")
FACULTY2 = person("emp-1002", "faculty", "Ula Faculty", "Main Building")


class ServiceTestCase(unittest.TestCase):
    """Gives each test a fresh database. Use self.reload() to simulate closing and reopening the program."""

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.folder = self._folder.name
        self.reload()

    def reload(self):
        self.tickets, self.accounts, self.audit = build_services(
            os.path.join(self.folder, "test.db"), iterations=1000)

    def tearDown(self):
        self._folder.cleanup()

    def add(self, issue, priority, actor=STAFF, reporter="Maria Santos", building="IT Building", room="Lab 1"):
        return self.tickets.add_ticket(actor, issue, reporter, building, room, priority)
