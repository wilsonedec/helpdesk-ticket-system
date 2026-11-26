"""The list of buildings people pick from. It is a plain text file, one building per line, so anyone can edit it.

The file is called buildings.txt and sits next to the database. The first time the system starts, it is copied
from database/sample_buildings.txt. After that, the system never overwrites it, so your edits are safe.
The file is read every time the list is asked for, so a change shows up without restarting anything.
"""
import hashlib
import os
import shutil

from ...settings import MAX_BUILDING_LENGTH, sample_buildings_path


# The list that came with the first versions (a made-up school). If buildings.txt still holds exactly that,
# nobody edited it, so it is replaced by the current list. A file that someone edited is never touched.
FIRST_SAMPLE_SHA256 = "5914be004c7595346cf09709c03cfc2ba0eaccdbe6409c1a602449b2c0b0d152"


def _fingerprint(text):
    clean = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip().split("\n"))
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def _is_untouched_first_sample(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return _fingerprint(handle.read()) == FIRST_SAMPLE_SHA256
    except OSError:
        return False


def ensure_building_file(path):
    """Create buildings.txt from the sample the first time. A file that somebody edited is never overwritten."""
    if os.path.exists(path) and not _is_untouched_first_sample(path):
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(sample_buildings_path(), path)
    except OSError:
        pass                      # no file is fine: the list is just empty and people can type or use existing buildings


def read_building_names(path):
    """The names in the file: blank lines and lines that start with # are skipped, repeats are removed."""
    names = []
    seen = set()
    try:
        with open(path, encoding="utf-8-sig") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return names
    for line in lines:
        name = " ".join(line.split())[:MAX_BUILDING_LENGTH]
        if name and not name.startswith("#") and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return names
