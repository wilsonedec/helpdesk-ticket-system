"""What a person can change about themselves: their name and their profile picture."""
from ...errors import ConflictError, NotFoundError
from ...settings import ROLE_FACULTY
from ..audit_trail import CATEGORY_ACCOUNT
from .names import make_full_name


class ProfileMixin:
    """Needs the shared state of AccountCore (self._users, self._roster, self._pictures, ...)."""

    def change_name(self, actor, first_name, last_name):
        """Anyone can edit their own name: the first name and the last name. A faculty member's name in the roster follows.

        Tickets keep the name that was shown when something happened.
        """
        first_name, last_name = self._clean_names(first_name, last_name)
        with self._lock:
            user = self._require(actor["key"])
            full_name = make_full_name(first_name, last_name)
            if user["full_name"] == full_name:
                raise ConflictError("That is already your name.")
            old = user["full_name"]
            user.update(first_name=first_name, last_name=last_name, full_name=full_name)
            self._db.update_name(user["username_key"], first_name, last_name, full_name)
            if user["role"] == ROLE_FACULTY:
                self._roster.set_names(user["username_key"], first_name, last_name)         # the administrator sees the new name too
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Changed name", f"{old} to {full_name}")
            return self.public(user)

    def set_photo(self, actor, data):
        """Save a new profile picture. `data` is the bytes of a JPG, PNG or WebP file."""
        with self._lock:
            user = self._require(actor["key"])
            filename = self._pictures.save("profiles", data)
            old = user["photo"]
            user["photo"] = filename
            self._db.update_photo(user["username_key"], filename)
            self._pictures.delete("profiles", old)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Changed photo")
            return self.public(user)

    def remove_photo(self, actor):
        """Delete the profile picture of this person."""
        with self._lock:
            user = self._require(actor["key"])
            if not user["photo"]:
                raise ConflictError("You do not have a photo to remove.")
            self._pictures.delete("profiles", user["photo"])
            user["photo"] = ""
            self._db.update_photo(user["username_key"], "")
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Removed photo")
            return self.public(user)

    def photo_file(self, key):
        """(path, mimetype) of someone's photo."""
        with self._lock:
            user = self.get(key)
            path = self._pictures.path("profiles", user["photo"]) if user and user["photo"] else None
            if path is None:
                raise NotFoundError("No photo.")
            return path, self._pictures.mimetype(user["photo"])
