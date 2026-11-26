"""Makes realistic sample tickets and a sample faculty roster for testing and for the demo.

Run `python -m backend.tools.sample_data` to rewrite database/sample_tickets.csv and database/sample_roster.csv.
"""
import csv
import os
import random
from datetime import datetime, timedelta

from ..settings import PRIORITY_NAMES, sample_csv_path, sample_roster_path

# (problem, usual priority)
PROBLEMS = [
    ("No internet connection", 1),
    ("Server is down", 1),
    ("Student records system is not loading", 1),
    ("Fire alarm panel shows a fault", 1),
    ("Projector shows no image", 2),
    ("Computer will not turn on", 2),
    ("Email account is locked", 2),
    ("Door access card reader not working", 2),
    ("CCTV camera is offline", 2),
    ("Cannot log in to the school portal", 3),
    ("Wi-Fi is very slow", 3),
    ("Printer is out of toner", 3),
    ("Monitor keeps flickering", 3),
    ("Password reset needed", 3),
    ("Speakers have no sound", 3),
    ("Biometric attendance is not scanning", 3),
    ("Smart TV will not connect", 3),
    ("Printer paper jam", 4),
    ("Keyboard keys not working", 4),
    ("Mouse is not responding", 4),
    ("Request to install new software", 4),
    ("Extension cord needed", 4),
]

BUILDINGS = {
    "IT Building": ["Lab 1", "Lab 2", "Lab 3", "Server Room"],
    "Main Building": ["Room 101", "Room 204", "Registrar", "Accounting Office", "Guidance Office", "Admissions"],
    "Science Building": ["Room 305", "Room 310", "Faculty Room"],
    "Library": ["Reading Area", "Front Desk"],
    "Clinic": ["Clinic Office"],
}

FIRST_NAMES = [
    "Maria", "Jose", "Ana", "Juan", "Carla", "Miguel", "Liza", "Paolo", "Grace", "Mark",
    "Jenny", "Ramon", "Bea", "Carlo", "Nina", "Joel", "Mika", "Dennis", "Rhea", "Allan",
]
LAST_NAMES = [
    "Santos", "Reyes", "Cruz", "Garcia", "Mendoza", "Torres", "Flores", "Ramos", "Dela Cruz",
    "Bautista", "Aquino", "Villanueva", "Castillo", "Navarro", "Pascual", "Lopez", "Rivera",
]

# How busy each hour of the day is (7 AM to 6 PM). Mid-morning is the busiest.
HOUR_WEIGHTS = {7: 3, 8: 6, 9: 9, 10: 10, 11: 8, 12: 4, 13: 5, 14: 8, 15: 8, 16: 6, 17: 4, 18: 2}


def spread_times(count, now, seed=None):
    """Realistic arrival times over the last three days, busiest in the morning. Returned oldest first."""
    rng = random.Random(seed)
    hours = list(HOUR_WEIGHTS)
    weights = list(HOUR_WEIGHTS.values())
    times = []
    for _ in range(count):
        days_back = rng.choices([0, 1, 2], weights=[5, 3, 2])[0]
        hour = rng.choices(hours, weights=weights)[0]
        moment = (now - timedelta(days=days_back)).replace(
            hour=hour, minute=rng.randrange(60), second=rng.randrange(60), microsecond=0)
        if moment > now:                       # an hour that has not happened yet today: use yesterday
            moment -= timedelta(days=1)
        times.append(moment)
    return sorted(times)


def generate(count, seed=None):
    """Return `count` tickets as dicts with issue, reporter, building, room and priority."""
    rng = random.Random(seed)
    tickets = []
    for _ in range(count):
        problem, priority = rng.choice(PROBLEMS)
        if rng.random() < 0.15:                # sometimes a problem is more or less serious than usual
            priority = min(4, max(1, priority + rng.choice([-1, 1])))
        building = rng.choice(list(BUILDINGS))
        last = rng.choice(LAST_NAMES)
        reporter = f"Prof. {last}" if rng.random() < 0.25 else f"{rng.choice(FIRST_NAMES)} {last}"
        tickets.append({"issue": problem, "reporter": reporter, "building": building,
                        "room": rng.choice(BUILDINGS[building]), "priority": priority})
    return tickets


def write_csv(path, count=1000, seed=2026):
    """The sample dataset used for testing and the demo."""
    start = datetime(2026, 10, 1, 8, 0, 0)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "issue", "building", "room", "reporter", "priority", "priority_label", "status", "created_at"])
        for i, t in enumerate(generate(count, seed), start=1):
            created = start + timedelta(minutes=3 * i)
            writer.writerow([
                f"T-{1000 + i}", t["issue"], t["building"], t["room"], t["reporter"], t["priority"],
                PRIORITY_NAMES[t["priority"]], "Waiting", created.strftime("%Y-%m-%dT%H:%M:%S"),
            ])


def write_roster_csv(path, count=12, seed=7):
    """A small faculty roster to try the Import CSV button. Columns: employee_id, full_name, building."""
    rng = random.Random(seed)
    names = set()
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["employee_id", "full_name", "building"])
        i = 0
        while i < count:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if name in names:
                continue
            names.add(name)
            writer.writerow([f"EMP-{2041 + i}", name, rng.choice(list(BUILDINGS))])
            i += 1


if __name__ == "__main__":
    os.makedirs(os.path.dirname(sample_csv_path()), exist_ok=True)
    write_csv(sample_csv_path())
    write_roster_csv(sample_roster_path())
    print("Wrote", sample_csv_path())
    print("Wrote", sample_roster_path())
