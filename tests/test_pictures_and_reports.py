"""Tests for the picture store and for the CSV and PDF exports."""
import csv
import io
import os
import re
import tempfile
import unittest

from backend.errors import ValidationError
from backend.services.picture_store import PictureStore, detect_extension
from backend.tools.reports import rows_to_csv, rows_to_pdf
from tests.helpers import JPEG, PNG, WEBP


class PictureStoreTests(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.store = PictureStore(self._folder.name)

    def tearDown(self):
        self._folder.cleanup()

    def test_the_kind_of_file_is_found_from_its_first_bytes(self):
        self.assertEqual([detect_extension(x) for x in (JPEG, PNG, WEBP, b"GIF89a", b"hello", b"")],
                         ["jpg", "png", "webp", None, None, None])

    def test_save_uses_a_random_name_and_the_right_folder(self):
        name = self.store.save("tickets", JPEG)
        self.assertRegex(name, r"^[0-9a-f]{32}\.jpg$")
        self.assertTrue(os.path.isfile(os.path.join(self._folder.name, "tickets", name)))
        self.assertNotEqual(self.store.save("tickets", JPEG), name)

    def test_names_that_try_to_escape_the_folder_are_not_found(self):
        for bad in ("../../etc/passwd", "..\\secret.jpg", "x.jpg", "", None, "a" * 32 + ".exe"):
            self.assertIsNone(self.store.path("tickets", bad))

    def test_delete_clear_and_unknown_folders(self):
        a = self.store.save("tickets", JPEG)
        b = self.store.save("profiles", PNG)
        self.store.delete("tickets", a)
        self.store.delete("tickets", a)                   # deleting twice is fine
        self.assertEqual(self.store.names("tickets"), [])
        self.store.clear("profiles")
        self.assertIsNone(self.store.path("profiles", b))
        with self.assertRaises(ValueError):
            self.store.save("elsewhere", JPEG)

    def test_empty_and_wrong_files_are_refused(self):
        for bad in (b"", b"text"):
            with self.assertRaises(ValidationError):
                self.store.save("tickets", bad)


class ReportTests(unittest.TestCase):
    def test_csv_quotes_commas_and_new_lines(self):
        text = rows_to_csv(["a", "b"], [["x, y", "line\nbreak"], ["plain", ""]])
        self.assertEqual(list(csv.reader(io.StringIO(text))), [["a", "b"], ["x, y", "line\nbreak"], ["plain", ""]])

    def test_pdf_is_a_valid_file_with_a_page_number_on_every_page(self):
        rows = [[f"T-{i}", "A long description " * 20, "IT Building"] for i in range(200)]
        pdf = rows_to_pdf("Tickets", "200 tickets", ["ID", "Issue", "Building"], rows, [1, 5, 2])
        self.assertTrue(pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF"))
        pages = int(re.search(rb"/Count (\d+)", pdf).group(1))
        self.assertGreater(pages, 3)
        self.assertEqual(pdf.count(b"/Type /Page "), pages)
        self.assertIn(b"(Page %d of %d)" % (pages, pages), pdf)

    def test_pdf_positions_table_matches_the_file(self):
        pdf = rows_to_pdf("T", "s", ["A"], [["x"]], [1])
        start = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
        self.assertTrue(pdf[start:].startswith(b"xref"))
        offsets = re.findall(rb"(\d{10}) 00000 n", pdf)
        for number, offset in enumerate(offsets, start=1):
            self.assertTrue(pdf[int(offset):].startswith(b"%d 0 obj" % number))

    def test_pdf_handles_an_empty_table_odd_characters_and_brackets(self):
        empty = rows_to_pdf("Empty", "none", ["A", "B"], [], [1, 1])
        self.assertIn(b"(No records.)", empty)
        odd = rows_to_pdf("Odd", "s", ["Name"], [["Mu\u00f1oz (Room 5) \\ \u2603 \u20ac"], ["tab\tand\nnewline"]], [1])
        self.assertIn(b"Mu\xf1oz \\(Room 5\\) \\\\ ? ", odd)      # n with a tilde is kept, the snowman becomes a question mark


if __name__ == "__main__":
    unittest.main()
