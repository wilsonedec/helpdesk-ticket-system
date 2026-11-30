"""The WSGI file for PythonAnywhere (the free web hosting). Copy ALL of this file into the "WSGI configuration file"
of the Web tab. Change `markedec` to your own PythonAnywhere username. The steps are in docs/guide-pythonanywhere.md.
"""
import os
import sys

PROJECT = "/home/markedec/HelpdeskTicketSystem"      # the unzipped project folder
DATA = "/home/markedec/helpdesk_data"                # the database and pictures live here, outside the code

os.makedirs(DATA, exist_ok=True)
os.environ["HELPDESK_DATA_DIR"] = DATA
os.environ["HELPDESK_HTTPS"] = "1"

if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from backend.wsgi import application  # noqa: E402,F401
