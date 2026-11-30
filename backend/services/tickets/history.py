"""Undo and Redo.

  Stack   the Undo button. The last action goes on top, and it is the first one to be undone.
  Stack   the Redo button, a second stack. Undo moves an action from the first stack to the second one.

Every action is saved as a small record: what it was, which ticket, who did it, and how the ticket looked before.
A new action ends the Redo line, because the old future no longer fits.
Only the person who did the action, or the administrator, can undo or redo it.
"""
from ...data_structures import Stack
from ...errors import ConflictError, PermissionDenied
from ...settings import ROLE_ADMIN
from ..audit_trail import CATEGORY_TICKET
from .rules import is_staff


class ActionHistory:
    """The Undo and Redo stacks, and the rule about who may undo what."""
    def __init__(self, store, audit):
        self._store = store
        self._audit = audit
        self._undo = Stack()
        self._redo = Stack()

    def clear(self):
        self._undo.clear()
        self._redo.clear()

    def forget_redo(self):
        self._redo.clear()

    @property
    def undo_depth(self):
        return len(self._undo)

    @property
    def redo_depth(self):
        return len(self._redo)

    # ---------------------------------------------------------------- saving an action
    def remember(self, actor, action, ticket, label, before=None):
        """Push an Undo step. Only staff actions can be undone. Any new action ends the Redo line."""
        self._redo.clear()
        if is_staff(actor):
            self._undo.push({"action": action, "ticket_id": ticket["id"], "label": label,
                             "actor_key": actor["key"], "before": before})

    # ---------------------------------------------------------------- what the buttons show
    @staticmethod
    def _allowed(actor, record):
        return bool(record and is_staff(actor) and (actor["role"] == ROLE_ADMIN or record["actor_key"] == actor["key"]))

    def buttons_for(self, actor):
        """Which buttons are on for this person, and what they would do."""
        last = self._undo.peek()
        nxt = self._redo.peek()
        can_undo = self._allowed(actor, last)
        can_redo = self._allowed(actor, nxt)
        return {
            "can_undo": can_undo, "undo_label": last["label"] if can_undo else None,
            "can_redo": can_redo, "redo_label": nxt["label"] if can_redo else None,
        }

    @staticmethod
    def _check_person(actor, record, verb):
        if record["actor_key"] != actor["key"] and actor["role"] != ROLE_ADMIN:
            raise PermissionDenied(
                f"The last action was done by someone else. Only that person or the administrator can {verb} it.")

    # ---------------------------------------------------------------- the two buttons
    def undo(self, actor):
        """Reverse the most recent action. The undone action moves to the Redo stack."""
        record = self._undo.peek()
        if record is None:
            raise ConflictError("There is nothing to undo.")
        self._check_person(actor, record, "undo")
        self._undo.pop()
        ticket = self._store.tickets.get(record["ticket_id"])
        if ticket is None:
            raise ConflictError("That ticket no longer exists, so the action cannot be undone.")

        redo_record = dict(record)
        if record["action"] == "add":
            saved = dict(ticket)
            saved["picture"] = ""                    # the picture file is deleted together with the ticket
            redo_record["ticket"] = saved
            self._store.forget(ticket)
        else:
            redo_record["after"] = self._store.snapshot(ticket)     # remember how it looked, so Redo can do it again
            self._store.change(ticket, **record["before"])
        self._redo.push(redo_record)
        self._audit.record(actor["username"], CATEGORY_TICKET, "Undid action", record["label"])
        return {"message": f"Undone: {record['label']}"}

    def redo(self, actor):
        """Do again the action that Undo just took back. The action moves back to the Undo stack."""
        record = self._redo.peek()
        if record is None:
            raise ConflictError("There is nothing to redo.")
        self._check_person(actor, record, "redo")
        self._redo.pop()
        if record["action"] == "add":
            self._store.add(dict(record["ticket"]))
        else:
            ticket = self._store.tickets.get(record["ticket_id"])
            if ticket is None:
                raise ConflictError("That ticket no longer exists, so the action cannot be redone.")
            self._store.change(ticket, **record["after"])
        step = {k: v for k, v in record.items() if k not in ("after", "ticket")}
        self._undo.push(step)
        self._audit.record(actor["username"], CATEGORY_TICKET, "Redid action", record["label"])
        return {"message": f"Redone: {record['label']}"}
