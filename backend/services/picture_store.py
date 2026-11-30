"""Keeps pictures in a folder. A file is only saved if it really is a JPG, PNG or WebP picture.

All pictures sent by users live under one folder (database/uploads):
  tickets/   the pictures of problems, one per ticket
  profiles/  profile photos
The database only remembers each file's name. The file names are random, so a name given by the user is never used.
"""
import os
import re
import secrets

from ..errors import ValidationError
from ..settings import UPLOAD_MAX_BYTES

MIMETYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
KINDS = ("tickets", "profiles")
_NAME_PATTERN = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")


def detect_extension(data):
    """Look at the first bytes of the file, not at its name. Returns jpg, png, webp or None."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


class PictureStore:
    """Saves, reads and deletes the picture files in the uploads folder."""
    def __init__(self, root):
        self.root = root

    def _folder(self, kind):
        if kind not in KINDS:
            raise ValueError(f"Unknown picture folder: {kind}")
        folder = os.path.join(self.root, kind)
        os.makedirs(folder, exist_ok=True)
        return folder

    def save(self, kind, data):
        """Save a picture and return its new file name."""
        if not data:
            raise ValidationError("Choose a picture first.")
        if len(data) > UPLOAD_MAX_BYTES:
            raise ValidationError(f"That picture is too big. Use one up to {UPLOAD_MAX_BYTES // (1024 * 1024)} MB.")
        extension = detect_extension(data)
        if extension is None:
            raise ValidationError("Use a JPG, PNG or WebP picture.")
        name = f"{secrets.token_hex(16)}.{extension}"
        with open(os.path.join(self._folder(kind), name), "wb") as f:
            f.write(data)
        return name

    def path(self, kind, filename):
        """The full path of a saved picture, or None if the name is not valid or the file is missing."""
        if not isinstance(filename, str) or not _NAME_PATTERN.match(filename):
            return None
        full = os.path.join(self._folder(kind), filename)
        return full if os.path.isfile(full) else None

    @staticmethod
    def mimetype(filename):
        return MIMETYPES.get(filename.rsplit(".", 1)[-1], "application/octet-stream")

    def delete(self, kind, filename):
        full = self.path(kind, filename)
        if full:
            os.remove(full)

    def names(self, kind):
        return [n for n in os.listdir(self._folder(kind)) if _NAME_PATTERN.match(n)]

    def clear(self, kind):
        for name in self.names(kind):
            self.delete(kind, name)
