"""Tests for the ticket rules."""
import os
import time
import unittest

from backend.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from backend.services.tickets.rules import normalize_ticket_id
from tests.helpers import ADMIN, FACULTY, FACULTY2, JPEG, PNG, STAFF, STAFF2, ServiceTestCase


class AddAndProcessTests(ServiceTestCase):
    def test_ids_count_up_from_1001(self):
        self.assertEqual(self.add("a", 3)["id"], "T-1001")
        self.assertEqual(self.add("b", 3)["id"], "T-1002")

    def test_urgent_ticket_is_processed_first_even_if_added_last(self):
        self.add("mouse broken", 4)
        self.add("password reset", 3)
        self.add("server down", 1)
        order = [self.tickets.process_next(STAFF)["issue"] for _ in range(3)]
        self.assertEqual(order, ["server down", "password reset", "mouse broken"])

    def test_same_priority_is_first_come_first_served(self):
        first = self.add("first", 2)
        self.add("second", 2)
        self.assertEqual(self.tickets.process_next(STAFF)["id"], first["id"])

    def test_process_next_with_nothing_waiting(self):
        with self.assertRaises(NotFoundError):
            self.tickets.process_next(STAFF)

    def test_processed_ticket_is_in_progress_and_remembers_who_took_it(self):
        ticket = self.add("a", 1)
        self.tickets.process_next(STAFF)
        found = self.tickets.find(STAFF, ticket["id"])
        self.assertEqual((found["status"], found["handled_by"]), ("In progress", "Sam Staff"))

    def test_queue_position_and_waiting_time(self):
        self.add("a", 1)
        second = self.add("b", 3)
        self.add("c", 2)
        found = self.tickets.find(STAFF, second["id"])
        self.assertEqual((found["queue_position"], found["waited_minutes"]), (3, 0))

    def test_the_location_is_saved(self):
        ticket = self.add("a", 1, building="Main Building", room="Room 204")
        found = self.tickets.find(STAFF, ticket["id"])
        self.assertEqual((found["building"], found["room"]), ("Main Building", "Room 204"))


class ValidationTests(ServiceTestCase):
    def test_rejects_bad_input(self):
        bad = [dict(issue="", reporter="Maria", building="B", room="R", priority=3),
               dict(issue="x", reporter="", building="B", room="R", priority=3),
               dict(issue="x", reporter="Maria", building="", room="R", priority=3),
               dict(issue="x", reporter="Maria", building="B", room="", priority=3),
               dict(issue="x", reporter="Maria", building="B", room="R", priority=9),
               dict(issue="x", reporter="Maria", building="B", room="R", priority="abc"),
               dict(issue="x" * 201, reporter="Maria", building="B", room="R", priority=3),
               dict(issue="x", reporter="y" * 61, building="B", room="R", priority=3),
               dict(issue="x", reporter="Maria", building="b" * 41, room="R", priority=3),
               dict(issue="x", reporter="Maria", building="B", room="r" * 21, priority=3),
               dict(issue=None, reporter="Maria", building="B", room="R", priority=3)]
        for fields in bad:
            with self.assertRaises(ValidationError, msg=fields):
                self.tickets.add_ticket(STAFF, fields["issue"], fields["reporter"], fields["building"],
                                        fields["room"], fields["priority"])
        self.assertEqual(self.tickets.summary(STAFF)["total"], 0)

    def test_trims_spaces(self):
        ticket = self.tickets.add_ticket(STAFF, "  no internet  ", "  Ana  ", "  IT   Building ", " Lab  2 ", "1")
        self.assertEqual((ticket["issue"], ticket["reporter"], ticket["building"], ticket["room"]),
                         ("no internet", "Ana", "IT Building", "Lab 2"))

    def test_faculty_always_report_for_themselves_from_their_own_building(self):
        ticket = self.tickets.add_ticket(FACULTY, "printer jam", "Someone Else", "Library", "Room 5", 3)
        self.assertEqual((ticket["reporter"], ticket["building"], ticket["created_by"]),
                         ("Uma Faculty", "IT Building", "emp-1001"))


class ResolveReopenPriorityAndAssignTests(ServiceTestCase):
    def test_resolving_a_waiting_ticket_removes_it_from_the_line(self):
        a = self.add("a", 1)
        b = self.add("b", 2)
        self.tickets.resolve(STAFF, a["id"])
        self.assertEqual(self.tickets.summary(STAFF)["waiting"], 1)
        self.assertEqual(self.tickets.process_next(STAFF)["id"], b["id"])

    def test_resolve_twice_is_a_conflict(self):
        t = self.add("a", 1)
        self.tickets.resolve(STAFF, t["id"])
        with self.assertRaises(ConflictError):
            self.tickets.resolve(STAFF, t["id"])

    def test_resolve_unknown_ticket(self):
        with self.assertRaises(NotFoundError):
            self.tickets.resolve(STAFF, "T-9999")

    def test_reopen_puts_a_resolved_ticket_back_in_line(self):
        urgent = self.add("urgent", 1)
        self.add("low", 4)
        self.tickets.resolve(STAFF, urgent["id"])
        reopened = self.tickets.reopen(STAFF, urgent["id"])
        self.assertEqual(reopened["status"], "Waiting")
        self.assertEqual(self.tickets.summary(STAFF)["next_up"]["id"], urgent["id"])

    def test_only_resolved_tickets_can_be_reopened(self):
        t = self.add("a", 1)
        with self.assertRaises(ConflictError):
            self.tickets.reopen(STAFF, t["id"])

    def test_change_priority_moves_the_ticket_in_line(self):
        low = self.add("low", 4)
        self.add("normal", 3)
        self.tickets.change_priority(STAFF, low["id"], 1)
        self.assertEqual(self.tickets.summary(STAFF)["next_up"]["id"], low["id"])

    def test_change_priority_rules(self):
        t = self.add("a", 2)
        with self.assertRaises(ConflictError):
            self.tickets.change_priority(STAFF, t["id"], 2)
        with self.assertRaises(ValidationError):
            self.tickets.change_priority(STAFF, t["id"], 9)
        self.tickets.process_next(STAFF)
        with self.assertRaises(ConflictError):
            self.tickets.change_priority(STAFF, t["id"], 1)

    def test_assign_to_myself_keeps_the_place_in_line(self):
        first = self.add("first", 2)
        second = self.add("second", 2)
        assigned = self.tickets.assign(STAFF2, second["id"])
        self.assertEqual((assigned["handled_by"], assigned["status"], assigned["queue_position"]), ("Sue Staff", "Waiting", 2))
        self.assertEqual(self.tickets.process_next(STAFF)["id"], first["id"])

    def test_assign_rules(self):
        t = self.add("a", 1)
        self.tickets.assign(STAFF, t["id"])
        with self.assertRaises(ConflictError):
            self.tickets.assign(STAFF, t["id"])
        self.tickets.resolve(STAFF, t["id"])
        with self.assertRaises(ConflictError):
            self.tickets.assign(STAFF2, t["id"])


class UndoTests(ServiceTestCase):
    def test_nothing_to_undo(self):
        with self.assertRaises(ConflictError):
            self.tickets.undo(STAFF)

    def test_undo_add(self):
        t = self.add("a", 1)
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.summary(STAFF)["total"], 0)
        with self.assertRaises(NotFoundError):
            self.tickets.find(STAFF, t["id"])

    def test_the_number_of_an_undone_ticket_is_used_again(self):
        for name in ("one", "two", "three"):
            self.add(name, 3)
        self.tickets.undo(STAFF)                      # takes back T-1003
        self.assertEqual(self.add("new", 3)["id"], "T-1003")
        self.reload()                                 # and it is still T-1004 next, even after a restart
        self.assertEqual(self.add("next", 3)["id"], "T-1004")

    def test_the_number_is_not_reused_when_a_newer_ticket_exists(self):
        self.add("staff ticket", 3, actor=STAFF)              # T-1001
        self.tickets.add_ticket(FACULTY, "newer", "x", "x", "R1", 3)    # T-1002, not part of Undo
        self.tickets.undo(STAFF)                               # removes T-1001
        self.assertEqual(self.add("next", 3)["id"], "T-1003")

    def test_undo_process_puts_the_ticket_back_in_its_place(self):
        self.add("low", 4)
        urgent = self.add("urgent", 1)
        self.tickets.process_next(STAFF)
        self.tickets.undo(STAFF)
        found = self.tickets.find(STAFF, urgent["id"])
        self.assertEqual((found["status"], found["handled_by"]), ("Waiting", ""))
        self.assertEqual(self.tickets.summary(STAFF)["next_up"]["id"], urgent["id"])

    def test_undo_resolve_from_waiting_and_from_in_progress(self):
        a = self.add("a", 1)
        self.tickets.resolve(STAFF, a["id"])
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, a["id"])["status"], "Waiting")
        self.tickets.process_next(STAFF)
        self.tickets.resolve(STAFF, a["id"])
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, a["id"])["status"], "In progress")

    def test_undo_reopen_priority_and_assign(self):
        t = self.add("a", 3)
        self.tickets.resolve(STAFF, t["id"])
        self.tickets.reopen(STAFF, t["id"])
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, t["id"])["status"], "Resolved")
        self.tickets.undo(STAFF)
        self.tickets.change_priority(STAFF, t["id"], 1)
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, t["id"])["priority_label"], "Normal")
        self.tickets.assign(STAFF, t["id"])
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, t["id"])["handled_by"], "")

    def test_undo_goes_back_one_step_at_a_time(self):
        self.add("a", 2)
        self.add("b", 2)
        self.tickets.process_next(STAFF)
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.summary(STAFF)["undo_label"], "Added T-1002")
        self.tickets.undo(STAFF)
        self.tickets.undo(STAFF)
        self.assertFalse(self.tickets.summary(STAFF)["can_undo"])

    def test_undo_is_saved_to_the_database(self):
        t = self.add("a", 1)
        self.tickets.process_next(STAFF)
        self.tickets.undo(STAFF)
        self.reload()
        self.assertEqual(self.tickets.find(STAFF, t["id"])["status"], "Waiting")

    def test_only_the_same_person_or_the_admin_can_undo(self):
        self.add("a", 1, actor=STAFF)
        with self.assertRaises(PermissionDenied):
            self.tickets.undo(STAFF2)
        self.assertFalse(self.tickets.summary(STAFF2)["can_undo"])
        self.assertTrue(self.tickets.summary(ADMIN)["can_undo"])
        self.tickets.undo(ADMIN)
        self.assertEqual(self.tickets.summary(STAFF)["total"], 0)

    def test_tickets_sent_by_faculty_are_not_part_of_undo(self):
        self.add("staff ticket", 2, actor=STAFF)
        self.tickets.add_ticket(FACULTY, "faculty ticket", "x", "x", "R1", 2)
        self.assertEqual(self.tickets.summary(STAFF)["undo_label"], "Added T-1001")

    def test_undoing_an_add_also_removes_its_notes_and_picture(self):
        t = self.add("a", 1)
        self.tickets.add_note(STAFF, t["id"], "a note")
        self.tickets.set_picture(STAFF, t["id"], JPEG)
        folder = os.path.join(self.folder, "uploads", "tickets")
        self.assertEqual(len(os.listdir(folder)), 1)
        self.tickets.undo(STAFF)
        self.assertEqual(os.listdir(folder), [])


class RedoTests(ServiceTestCase):
    def test_nothing_to_redo(self):
        with self.assertRaises(ConflictError):
            self.tickets.redo(STAFF)
        self.assertFalse(self.tickets.summary(STAFF)["can_redo"])

    def test_redo_puts_back_an_undone_add(self):
        t = self.add("a", 1)
        self.tickets.undo(STAFF)
        self.assertTrue(self.tickets.summary(STAFF)["can_redo"])
        self.tickets.redo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, t["id"])["status"], "Waiting")
        self.assertEqual(self.tickets.summary(STAFF)["next_up"]["id"], t["id"])
        self.assertEqual(self.add("b", 3)["id"], "T-1002")
        self.reload()
        self.assertEqual(self.tickets.find(STAFF, t["id"])["issue"], "a")

    def test_redo_process_resolve_and_priority(self):
        a = self.add("a", 3)
        self.tickets.process_next(STAFF)
        self.tickets.undo(STAFF)
        self.tickets.redo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, a["id"])["status"], "In progress")
        self.tickets.resolve(STAFF, a["id"])
        self.tickets.undo(STAFF)
        self.tickets.redo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, a["id"])["status"], "Resolved")
        b = self.add("b", 4)
        self.tickets.change_priority(STAFF, b["id"], 1)
        self.tickets.undo(STAFF)
        self.tickets.redo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, b["id"])["priority_label"], "Urgent")

    def test_undo_after_redo_works_again(self):
        a = self.add("a", 2)
        self.tickets.process_next(STAFF)
        self.tickets.undo(STAFF)
        self.tickets.redo(STAFF)
        self.tickets.undo(STAFF)
        self.assertEqual(self.tickets.find(STAFF, a["id"])["status"], "Waiting")

    def test_a_new_action_clears_redo(self):
        self.add("a", 2)
        self.tickets.undo(STAFF)
        self.add("b", 2)
        self.assertFalse(self.tickets.summary(STAFF)["can_redo"])
        with self.assertRaises(ConflictError):
            self.tickets.redo(STAFF)

    def test_a_ticket_from_faculty_clears_redo(self):
        self.add("a", 2)
        self.tickets.undo(STAFF)
        self.tickets.add_ticket(FACULTY, "x", "x", "x", "R1", 3)
        self.assertFalse(self.tickets.summary(STAFF)["can_redo"])

    def test_only_the_same_person_or_the_admin_can_redo(self):
        self.add("a", 1, actor=STAFF)
        self.tickets.undo(STAFF)
        with self.assertRaises(PermissionDenied):
            self.tickets.redo(STAFF2)
        self.assertFalse(self.tickets.summary(STAFF2)["can_redo"])
        self.tickets.redo(ADMIN)
        self.assertEqual(self.tickets.summary(STAFF)["total"], 1)


class SampleTicketTests(ServiceTestCase):
    def test_delete_samples_keeps_the_real_tickets(self):
        real = self.add("real ticket", 1)
        self.tickets.seed(ADMIN, 60)
        self.assertEqual(self.tickets.summary(ADMIN)["total"], 61)
        self.assertEqual(self.tickets.inside()["sample_count"], 60)
        result = self.tickets.remove_samples(ADMIN)
        self.assertEqual(result["removed"], 60)
        self.assertEqual(self.tickets.summary(ADMIN)["total"], 1)
        self.assertEqual(self.tickets.find(ADMIN, real["id"])["issue"], "real ticket")
        self.assertEqual(self.tickets.inside()["sample_count"], 0)

    def test_samples_are_remembered_after_a_restart(self):
        self.add("real ticket", 2)
        self.tickets.seed(ADMIN, 25)
        self.reload()
        self.assertEqual(self.tickets.inside()["sample_count"], 25)
        self.tickets.remove_samples(ADMIN)
        self.assertEqual(self.tickets.summary(ADMIN)["total"], 1)

    def test_delete_samples_also_removes_processed_sample_tickets_and_their_notes(self):
        self.tickets.seed(ADMIN, 10)
        top = self.tickets.process_next(ADMIN)
        self.tickets.add_note(ADMIN, top["id"], "checking")
        self.tickets.remove_samples(ADMIN)
        self.assertEqual(self.tickets.summary(ADMIN)["total"], 0)
        self.assertEqual(self.tickets.inside()["heap_size"], 0)

    def test_new_numbers_continue_after_samples_are_deleted(self):
        self.add("real", 3)
        self.tickets.seed(ADMIN, 5)
        self.tickets.remove_samples(ADMIN)
        self.assertEqual(self.add("next", 3)["id"], "T-1002")

    def test_nothing_to_delete(self):
        self.add("real", 3)
        with self.assertRaises(ConflictError):
            self.tickets.remove_samples(ADMIN)

    def test_sample_pictures_are_deleted(self):
        self.tickets.seed(ADMIN, 3)
        top = self.tickets.process_next(ADMIN)
        self.tickets.set_picture(ADMIN, top["id"], JPEG)
        folder = os.path.join(self.folder, "uploads", "tickets")
        self.assertEqual(len(os.listdir(folder)), 1)
        self.tickets.remove_samples(ADMIN)
        self.assertEqual(os.listdir(folder), [])


class HandoverTests(ServiceTestCase):
    """Another IT staff member takes a ticket over (for example in an emergency). The record shows it."""

    def test_taking_over_a_ticket_is_recorded_as_a_handover(self):
        ticket = self.add("Server room is hot", 1, actor=STAFF)
        self.tickets.process_next(STAFF)
        self.tickets.assign(STAFF2, ticket["id"])
        shown = self.tickets.find(STAFF2, ticket["id"])
        self.assertEqual(shown["handled_by"], "Sue Staff")
        handover = [e for e in shown["history"] if e["action"] == "Handed over ticket"]
        self.assertEqual(len(handover), 1)
        self.assertIn("handed over from Sam Staff to Sue Staff", handover[0]["details"])
        self.assertEqual(handover[0]["username"], "staff2")

    def test_history_lists_the_events_of_that_ticket_only_newest_first(self):
        first = self.add("one", 2, actor=STAFF)
        other = self.add("two", 3, actor=STAFF)
        self.tickets.process_next(STAFF)                                   # takes "one" (more urgent)
        self.tickets.assign(STAFF2, first["id"])
        self.tickets.resolve(STAFF2, first["id"])
        actions = [e["action"] for e in self.tickets.find(STAFF, first["id"])["history"]]
        self.assertEqual(actions, ["Resolved ticket", "Handed over ticket", "Processing ticket", "Added ticket"])
        self.assertEqual([e["action"] for e in self.tickets.find(STAFF, other["id"])["history"]], ["Added ticket"])

    def test_giving_a_waiting_ticket_to_someone_is_an_assignment_not_a_handover(self):
        ticket = self.add("lamp", 3, actor=STAFF)
        self.tickets.assign(STAFF2, ticket["id"])
        actions = [e["action"] for e in self.tickets.find(STAFF, ticket["id"])["history"]]
        self.assertEqual(actions[0], "Assigned ticket")
        self.assertNotIn("Handed over ticket", actions)

    def test_undoing_a_handover_gives_the_ticket_back_and_the_history_shows_it(self):
        ticket = self.add("fan", 2, actor=STAFF)
        self.tickets.process_next(STAFF)
        self.tickets.assign(STAFF2, ticket["id"])
        self.tickets.undo(STAFF2)
        shown = self.tickets.find(STAFF, ticket["id"])
        self.assertEqual(shown["handled_by"], "Sam Staff")
        self.assertEqual(shown["history"][0]["action"], "Undid action")

    def test_a_ticket_number_does_not_pick_up_the_events_of_a_longer_number(self):
        ticket = self.add("one", 3, actor=STAFF)
        self.audit.record("staff1", "ticket", "Added ticket", ticket["id"] + "0 (Normal): a different, longer number")
        actions = [e["details"] for e in self.tickets.find(STAFF, ticket["id"])["history"]]
        self.assertEqual(len(actions), 1)

    def test_faculty_do_not_get_the_history(self):
        ticket = self.tickets.add_ticket(FACULTY, "No internet", "x", "x", "Lab 2", 2)
        self.assertNotIn("history", self.tickets.find(FACULTY, ticket["id"]))


class VisibilityTests(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.mine = self.tickets.add_ticket(FACULTY, "Printer jam in the library", "x", "x", "Room 1", 3)
        self.other = self.tickets.add_ticket(FACULTY2, "Projector is broken", "x", "x", "Room 2", 2)
        self.staffs = self.add("Server is down", 1)

    def test_faculty_only_see_their_own_tickets(self):
        self.assertEqual(self.tickets.find(FACULTY, self.mine["id"])["id"], self.mine["id"])
        for ticket in (self.other, self.staffs):
            with self.assertRaises(NotFoundError):
                self.tickets.find(FACULTY, ticket["id"])
        self.assertEqual(self.tickets.page(FACULTY, "waiting")["total"], 1)
        self.assertEqual(self.tickets.summary(FACULTY)["waiting"], 1)

    def test_a_faculty_search_is_limited_to_their_tickets(self):
        self.assertEqual(self.tickets.search(FACULTY, "projector")["total"], 0)
        self.assertEqual(self.tickets.search(FACULTY, "printer")["total"], 1)
        self.assertEqual(self.tickets.search(FACULTY, self.other["id"])["total"], 0)

    def test_staff_see_everything(self):
        self.assertEqual(self.tickets.page(STAFF, "waiting")["total"], 3)

    def test_faculty_still_see_their_place_in_the_whole_line(self):
        self.assertEqual(self.tickets.page(FACULTY, "waiting")["items"][0]["queue_position"], 3)

    def test_the_summary_for_faculty_has_no_staff_panels(self):
        summary = self.tickets.summary(FACULTY)
        self.assertIsNone(summary["next_up"])
        self.assertEqual(summary["longest_waiting"], [])
        self.assertFalse(summary["can_undo"])

    def test_faculty_do_not_get_notes_in_the_ticket(self):
        self.tickets.add_note(STAFF, self.mine["id"], "internal")
        self.assertNotIn("notes", self.tickets.find(FACULTY, self.mine["id"]))
        self.assertEqual(self.tickets.find(STAFF, self.mine["id"])["notes"][0]["text"], "internal")


class NotesTests(ServiceTestCase):
    def test_add_and_list_notes(self):
        t = self.add("a", 1)
        note = self.tickets.add_note(STAFF, t["id"], "  Restarted the server.  ")
        self.assertEqual((note["author"], note["text"]), ("Sam Staff", "Restarted the server."))
        self.tickets.add_note(STAFF2, t["id"], "Checking again.")
        notes = self.tickets.find(STAFF, t["id"])["notes"]
        self.assertEqual([n["text"] for n in notes], ["Restarted the server.", "Checking again."])

    def test_note_rules(self):
        t = self.add("a", 1)
        for bad in ("", "   ", None, "x" * 301):
            with self.assertRaises(ValidationError):
                self.tickets.add_note(STAFF, t["id"], bad)
        with self.assertRaises(NotFoundError):
            self.tickets.add_note(STAFF, "T-9999", "hello")

    def test_notes_are_kept_after_a_restart(self):
        t = self.add("a", 1)
        self.tickets.add_note(STAFF, t["id"], "kept")
        self.reload()
        self.assertEqual(self.tickets.find(STAFF, t["id"])["notes"][0]["text"], "kept")


class PictureTests(ServiceTestCase):
    def test_a_picture_is_saved_in_the_uploads_folder_and_remembered_in_the_database(self):
        t = self.add("a", 1)
        self.assertFalse(t["has_picture"])
        saved = self.tickets.set_picture(STAFF, t["id"], JPEG)
        self.assertTrue(saved["has_picture"])
        files = os.listdir(os.path.join(self.folder, "uploads", "tickets"))
        self.assertEqual(files, [saved["picture_version"]])
        self.assertTrue(files[0].endswith(".jpg"))
        self.reload()
        self.assertTrue(self.tickets.find(STAFF, t["id"])["has_picture"])
        path, mimetype = self.tickets.picture_file(STAFF, t["id"])
        self.assertEqual((os.path.isfile(path), mimetype), (True, "image/jpeg"))

    def test_a_new_picture_replaces_the_old_one(self):
        t = self.add("a", 1)
        self.tickets.set_picture(STAFF, t["id"], JPEG)
        self.tickets.set_picture(STAFF, t["id"], PNG)
        files = os.listdir(os.path.join(self.folder, "uploads", "tickets"))
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0].endswith(".png"))

    def test_remove_picture(self):
        t = self.add("a", 1)
        self.tickets.set_picture(STAFF, t["id"], JPEG)
        self.tickets.remove_picture(STAFF, t["id"])
        self.assertEqual(os.listdir(os.path.join(self.folder, "uploads", "tickets")), [])
        with self.assertRaises(ConflictError):
            self.tickets.remove_picture(STAFF, t["id"])
        with self.assertRaises(NotFoundError):
            self.tickets.picture_file(STAFF, t["id"])

    def test_bad_pictures_are_refused(self):
        t = self.add("a", 1)
        for bad in (b"", b"just some text", b"GIF89a" + b"0" * 50, JPEG + b"0" * (2 * 1024 * 1024)):
            with self.assertRaises(ValidationError):
                self.tickets.set_picture(STAFF, t["id"], bad)
        self.assertFalse(self.tickets.find(STAFF, t["id"])["has_picture"])

    def test_faculty_can_add_a_picture_only_to_their_own_ticket(self):
        mine = self.tickets.add_ticket(FACULTY, "mine", "x", "x", "R1", 3)
        other = self.tickets.add_ticket(FACULTY2, "other", "x", "x", "R2", 3)
        self.assertTrue(self.tickets.set_picture(FACULTY, mine["id"], JPEG)["has_picture"])
        with self.assertRaises(NotFoundError):
            self.tickets.set_picture(FACULTY, other["id"], JPEG)
        with self.assertRaises(NotFoundError):
            self.tickets.picture_file(FACULTY, other["id"])

    def test_cleanup_removes_pictures_nobody_uses(self):
        t = self.add("a", 1)
        self.tickets.set_picture(STAFF, t["id"], JPEG)
        stray = os.path.join(self.folder, "uploads", "tickets", "0" * 32 + ".png")
        with open(stray, "wb") as f:
            f.write(PNG)
        self.assertEqual(self.tickets.cleanup(ADMIN)["removed_pictures"], 1)
        self.assertFalse(os.path.exists(stray))
        self.assertTrue(self.tickets.find(STAFF, t["id"])["has_picture"])

    def test_reset_deletes_the_pictures_too(self):
        t = self.add("a", 1)
        self.tickets.set_picture(STAFF, t["id"], JPEG)
        self.tickets.reset(ADMIN)
        self.assertEqual(os.listdir(os.path.join(self.folder, "uploads", "tickets")), [])


class SummaryAndNotificationTests(ServiceTestCase):
    def test_staff_summary(self):
        self.add("low", 4)
        self.add("urgent", 1)
        summary = self.tickets.summary(STAFF)
        self.assertEqual(summary["next_up"]["issue"], "urgent")
        self.assertEqual(summary["waiting_by_priority"], {"1": 1, "2": 0, "3": 0, "4": 1})
        self.assertEqual([t["issue"] for t in summary["longest_waiting"]], ["low", "urgent"])

    def test_hourly_counts_todays_tickets(self):
        for issue, priority in (("a", 1), ("b", 2)):
            ticket = self.add(issue, priority)
            day = ticket["created_at"][:10]
            self.tickets.store.tickets.get(ticket["id"])["created_at"] = day + "T10:15:00"     # inside the normal 7 AM to 6 PM chart
        hourly = self.tickets.hourly_today()
        self.assertEqual((hourly["today_total"], len(hourly["hours"]), hourly["hours"][0]["label"]), (2, 12, "7 AM"))

    def test_staff_are_told_about_new_tickets_from_others(self):
        self.tickets.add_ticket(FACULTY, "No internet in the lab", "x", "x", "Lab 2", 1)
        self.add("my own ticket", 3, actor=STAFF)                       # your own tickets never notify you
        items = self.tickets.notifications(STAFF)["items"]
        self.assertEqual(len(items), 1)
        self.assertIn("New ticket T-1001", items[0]["message"])

    def test_faculty_are_told_when_their_ticket_changes(self):
        mine = self.tickets.add_ticket(FACULTY, "printer", "x", "x", "R1", 3)
        self.assertEqual(self.tickets.notifications(FACULTY)["items"], [])
        time.sleep(1.1)
        self.tickets.process_next(STAFF)
        items = self.tickets.notifications(FACULTY)["items"]
        self.assertEqual(items[0]["message"], f"{mine['id']} is now in progress.")
        self.assertEqual(self.tickets.notifications(FACULTY2)["items"], [])

    def test_the_bell_keeps_the_newest_15_and_the_16th_pushes_out_the_oldest(self):
        for number in range(1, 18):
            self.tickets.add_ticket(FACULTY, f"problem {number}", "x", "x", "R1", 3)
        items = self.tickets.notifications(STAFF)["items"]
        self.assertEqual(len(items), 15)
        self.assertIn("T-1017", items[0]["message"])                    # the newest is first
        self.assertIn("T-1003", items[-1]["message"])                   # T-1001 and T-1002 were pushed out, the rest stay


class SearchTests(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.add("Projector shows no image", 2, reporter="Prof. Cruz", building="Science Building", room="Room 305")
        self.add("Printer is out of toner", 3, reporter="Ana Lopez", building="Main Building", room="Registrar")
        self.add("Printer paper jam", 4, reporter="Jose Reyes", building="Library", room="Front Desk")

    def test_search_by_id_formats(self):
        for text in ("T-1002", "t-1002", "1002", "T1002"):
            result = self.tickets.search(STAFF, text)
            self.assertEqual((result["mode"], result["items"][0]["id"]), ("id", "T-1002"))

    def test_unknown_id_gives_no_results(self):
        self.assertEqual(self.tickets.search(STAFF, "T-9999")["total"], 0)

    def test_keyword_search_ignores_case_and_returns_newest_first(self):
        result = self.tickets.search(STAFF, "PRINTER")
        self.assertEqual((result["mode"], [t["id"] for t in result["items"]]), ("keyword", ["T-1003", "T-1002"]))

    def test_keyword_search_matches_the_reporter_the_building_and_the_room(self):
        for word in ("cruz", "science", "305", "registrar"):
            self.assertEqual(self.tickets.search(STAFF, word)["total"], 1, word)

    def test_empty_search(self):
        with self.assertRaises(ValidationError):
            self.tickets.search(STAFF, "   ")


class PagingAndFilterTests(ServiceTestCase):
    def test_waiting_pages_follow_priority_order(self):
        self.tickets.seed(ADMIN, 120)
        first = self.tickets.page(STAFF, "waiting", 1, 25)
        self.assertEqual((first["total"], first["pages"], len(first["items"])), (120, 5, 25))
        second = self.tickets.page(STAFF, "waiting", 2, 25)
        keys = [(t["priority"], t["seq"]) for t in first["items"] + second["items"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(second["items"][0]["queue_position"], 26)

    def test_priority_and_building_filters(self):
        self.tickets.seed(ADMIN, 300)
        page = self.tickets.page(STAFF, "waiting", 1, 25, priority=1)
        self.assertTrue(page["items"] and all(t["priority"] == 1 for t in page["items"]))
        self.assertEqual(page["total"], self.tickets.summary(STAFF)["waiting_by_priority"]["1"])
        building = self.tickets.buildings(STAFF)[0]
        in_building = self.tickets.page(STAFF, "waiting", 1, 25, building=building["name"])
        self.assertEqual(in_building["total"], building["count"])
        self.assertTrue(all(t["building"] == building["name"] for t in in_building["items"]))
        with self.assertRaises(ValidationError):
            self.tickets.page(STAFF, "waiting", 1, 25, priority=9)

    def test_buildings_list_is_sorted_with_counts(self):
        self.add("a", 3, building="Library")
        self.add("b", 3, building="IT Building")
        self.add("c", 3, building="Library")
        self.assertEqual(self.tickets.buildings(STAFF), [{"name": "IT Building", "count": 1}, {"name": "Library", "count": 2}])
        self.assertEqual(self.tickets.buildings(FACULTY), [])

    def test_page_number_is_clamped(self):
        self.tickets.seed(ADMIN, 30)
        self.assertEqual(self.tickets.page(STAFF, "waiting", 99, 25)["page"], 2)
        self.assertEqual(self.tickets.page(STAFF, "waiting", 0, 25)["page"], 1)

    def test_empty_list_has_one_page(self):
        page = self.tickets.page(STAFF, "resolved")
        self.assertEqual((page["total"], page["pages"], page["items"]), (0, 1, []))

    def test_unknown_list(self):
        with self.assertRaises(ValidationError):
            self.tickets.page(STAFF, "nonsense")

    def test_in_progress_is_oldest_first_and_resolved_is_newest_first(self):
        ids = [self.add(f"t{i}", 3)["id"] for i in range(4)]
        for _ in range(4):
            self.tickets.process_next(STAFF)
        self.assertEqual([t["id"] for t in self.tickets.page(STAFF, "in_progress")["items"]], ids)
        self.tickets.resolve(STAFF, ids[0])
        time.sleep(1.1)
        self.tickets.resolve(STAFF, ids[1])
        self.assertEqual([t["id"] for t in self.tickets.page(STAFF, "resolved")["items"]], [ids[1], ids[0]])


class PersistenceAndToolsTests(ServiceTestCase):
    def test_everything_comes_back_after_a_restart(self):
        self.add("a", 3)
        urgent = self.add("b", 1)
        self.add("c", 2)
        self.tickets.process_next(STAFF)
        self.reload()
        summary = self.tickets.summary(STAFF)
        self.assertEqual((summary["waiting"], summary["in_progress"]), (2, 1))
        self.assertEqual(self.tickets.find(STAFF, urgent["id"])["status"], "In progress")
        self.assertEqual(self.add("d", 3)["id"], "T-1004")

    def test_the_activity_feed_scrolls_back_to_the_very_start(self):
        for i in range(45):
            self.add(f"ticket {i}", 3)
        first = self.audit.feed(None, 20)
        self.assertEqual((len(first["items"]), first["has_more"]), (20, True))
        ids = [e["id"] for e in first["items"]]
        self.assertEqual(ids, sorted(ids, reverse=True))
        second = self.audit.feed(ids[-1], 20)
        third = self.audit.feed(second["items"][-1]["id"], 20)
        self.assertEqual((len(second["items"]), second["has_more"], len(third["items"]), third["has_more"]),
                         (20, True, 5, False))
        everything = first["items"] + second["items"] + third["items"]
        self.assertEqual(len({e["id"] for e in everything}), 45)
        self.assertEqual(everything[-1]["details"].split(": ")[1], "ticket 0")

    def test_the_activity_feed_survives_a_restart_and_is_newest_first(self):
        self.add("a", 1)
        self.tickets.process_next(STAFF)
        self.reload()
        feed = self.audit.feed()["items"]
        self.assertEqual((feed[0]["action"], feed[0]["username"], feed[1]["action"]),
                         ("Processing ticket", "staff1", "Added ticket"))

    def test_reset_clears_tickets_and_their_history(self):
        self.add("a", 1)
        self.tickets.reset(ADMIN)
        self.assertEqual(self.tickets.summary(STAFF)["total"], 0)
        self.reload()
        self.assertEqual(self.tickets.summary(STAFF)["total"], 0)
        self.assertEqual(self.add("b", 1)["id"], "T-1001")
        self.assertEqual([e["action"] for e in self.audit.feed()["items"]], ["Added ticket", "Reset all tickets"])

    def test_inside_view(self):
        self.tickets.seed(ADMIN, 40)
        inside = self.tickets.inside()
        self.assertEqual((inside["heap_size"], len(inside["heap_preview"]), inside["table"]["stored"]), (40, 12, 40))

    def test_export_rows(self):
        self.add("first, with a comma", 1, building="Library", room="Front Desk")
        self.add("second", 3)
        rows = self.tickets.export_rows()
        self.assertEqual((len(rows), rows[0][:4]), (2, ["T-1001", "first, with a comma", "Library", "Front Desk"]))

    def test_an_old_database_is_upgraded(self):
        import sqlite3
        from backend.main import build_services
        path = os.path.join(self.folder, "old.db")
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE tickets (id TEXT PRIMARY KEY, seq INTEGER NOT NULL, issue TEXT NOT NULL, "
                     "reporter TEXT NOT NULL, priority INTEGER NOT NULL, status TEXT NOT NULL, "
                     "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
        conn.execute("INSERT INTO tickets VALUES ('T-1001', 1, 'Old ticket', 'Ana', 2, 'Waiting', "
                     "'2026-10-01T08:00:00', '2026-10-01T08:00:00')")
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, "
                     "username_key TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, role TEXT NOT NULL, "
                     "is_active INTEGER NOT NULL DEFAULT 1, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
        conn.execute("INSERT INTO users (username, username_key, full_name, role, password_hash, created_at) "
                     "VALUES ('ana', 'ana', 'Ana Cruz', 'user', 'x', '2026-10-01T08:00:00')")
        conn.commit()
        conn.close()
        tickets, accounts, _ = build_services(path, iterations=1000)
        found = tickets.find(STAFF, "T-1001")
        self.assertEqual((found["created_by"], found["building"], found["has_picture"]), ("", "", False))
        self.assertEqual(accounts.get("ana")["role"], "faculty")


class ScaleTests(ServiceTestCase):
    def test_handles_a_thousand_tickets_quickly(self):
        started = time.perf_counter()
        self.tickets.seed(ADMIN, 1000)
        self.assertEqual(self.tickets.summary(STAFF)["total"], 1000)
        self.tickets.search(STAFF, "printer")
        self.tickets.page(STAFF, "waiting", 1)
        for _ in range(200):
            self.tickets.process_next(STAFF)
        self.assertLess(time.perf_counter() - started, 10)

    def test_sample_tickets_have_a_location(self):
        self.tickets.seed(ADMIN, 50)
        self.assertTrue(all(t["building"] and t["room"] for t in self.tickets.page(STAFF, "waiting")["items"]))

    def test_seed_limits(self):
        for bad in (0, -5, 99999, "abc"):
            with self.assertRaises(ValidationError):
                self.tickets.seed(ADMIN, bad)


class NormalizeTests(unittest.TestCase):
    def test_formats(self):
        for raw in ("1042", "t1042", "T-1042", " t-1042 ", "T 1042"):
            self.assertEqual(normalize_ticket_id(raw), "T-1042")


if __name__ == "__main__":
    unittest.main()
