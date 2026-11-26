"""Settings and small helpers shared by the whole project."""
import os
import sys
import time

HOST = "127.0.0.1"
PORT = 5000

# ---- tickets ---------------------------------------------------------------
# A smaller number is more urgent, so the min-heap serves it first.
PRIORITY_NAMES = {1: "Urgent", 2: "High", 3: "Normal", 4: "Low"}

STATUS_WAITING = "Waiting"
STATUS_IN_PROGRESS = "In progress"
STATUS_RESOLVED = "Resolved"

PAGE_SIZE = 25
SEARCH_LIMIT = 100
ACTIVITY_LIMIT = 200          # how many recent events the linked list keeps
FEED_PAGE_SIZE = 20           # how many events the Recent activity box loads at a time
MAX_SEED = 5000
MAX_ISSUE_LENGTH = 200
MAX_REPORTER_LENGTH = 60
MAX_BUILDING_LENGTH = 40
MAX_ROOM_LENGTH = 20
MAX_EMAIL_LENGTH = 120
MAX_POSITION_LENGTH = 40
MAX_NOTE_LENGTH = 300
NOTIFICATION_LIMIT = 15           # the bell keeps the newest 15. A 16th pushes out the oldest one
HOURLY_FIRST_HOUR = 7         # the "tickets today by hour" chart starts at 7 AM
HOURLY_LAST_HOUR = 18         # and ends at 6 PM

# ---- pictures --------------------------------------------------------------
UPLOAD_MAX_BYTES = 2 * 1024 * 1024        # one picture: 2 MB
REQUEST_MAX_BYTES = 3 * 1024 * 1024       # the biggest request the server accepts

# ---- accounts --------------------------------------------------------------
ROLE_ADMIN = "admin"          # exactly one, made on the Setup page
ROLE_STAFF = "staff"          # IT staff, added by the administrator
ROLE_FACULTY = "faculty"      # people who report problems, from the roster
ROLES = (ROLE_ADMIN, ROLE_STAFF, ROLE_FACULTY)
STAFF_ROLES = (ROLE_ADMIN, ROLE_STAFF)
ROLE_LABELS = {ROLE_ADMIN: "Administrator", ROLE_STAFF: "IT Staff", ROLE_FACULTY: "Faculty"}

MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 60
MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 20
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
PASSWORD_ITERATIONS = 200_000
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 60
LOOKUP_LIMIT = 20             # how many employee ID checks one computer may do ...
LOOKUP_SECONDS = 60           # ... in this many seconds

# ---- email codes (sign up and forgot password) ---------------------------------
CODE_LENGTH = 6
CODE_MINUTES = 10                 # how long a code works
CODE_MAX_TRIES = 5                # wrong guesses before the code is cancelled
CODE_RESEND_SECONDS = 60          # wait this long before asking for another code
CODE_SENDS_PER_HOUR = 5           # codes for one email address in an hour
CODE_SENDS_PER_COMPUTER = 15      # codes asked from one computer in an hour

ROSTER_MAX_ROWS = 2000
ROSTER_CSV_MAX_BYTES = 300_000

AUDIT_PAGE_SIZE = 20
EXPORT_MAX_ROWS = 20000


# ---- folders ---------------------------------------------------------------
def resource_dir():
    """Main project folder (also works inside a PyInstaller .exe)."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def frontend_dir():
    """The folder of the web page: frontend/ (HTML, CSS, JavaScript)."""
    return os.path.join(resource_dir(), "frontend")


def data_dir():
    """Where the database lives: next to the .exe, or in the project folder."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def default_db_path():
    """The SQLite file. On a web host, set HELPDESK_DATA_DIR to keep it (and the uploads folder) outside the code folder."""
    folder = os.environ.get("HELPDESK_DATA_DIR")
    if folder:
        return os.path.join(folder, "helpdesk.db")
    return os.path.join(data_dir(), "database", "helpdesk.db")


def apply_timezone():
    """On a web host the clock is usually UTC. HELPDESK_TIMEZONE (for example Asia/Manila) makes every time in the system
    follow the school's clock. Does nothing when the setting is empty or the computer cannot switch zones (Windows)."""
    zone = os.environ.get("HELPDESK_TIMEZONE")
    if zone and hasattr(time, "tzset"):
        os.environ["TZ"] = zone
        time.tzset()


def sample_buildings_path():
    return os.path.join(resource_dir(), "database", "sample_buildings.txt")


def use_https():
    """True on a web host that serves the site over HTTPS (HELPDESK_HTTPS=1). Then the login cookie is HTTPS only."""
    return os.environ.get("HELPDESK_HTTPS") == "1"


def sample_csv_path():
    return os.path.join(data_dir(), "database", "sample_tickets.csv")


def cmdi_roster_path():
    """The real faculty and staff list of CMDI (names and offices, without emails yet)."""
    return os.path.join(resource_dir(), "database", "cmdi_faculty.csv")


def mail_settings_path():
    """The file with the Gmail settings. It sits next to the database, so a new upload of the code never changes it."""
    return os.path.join(os.path.dirname(default_db_path()), "mail_settings.txt")


def sample_mail_settings_path():
    return os.path.join(resource_dir(), "database", "sample_mail_settings.txt")


def sample_roster_path():
    return os.path.join(data_dir(), "database", "sample_roster.csv")
