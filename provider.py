import json
import os
import tempfile
from pathlib import Path

from filelock import FileLock

DATA_FOLDER = "data"


class BookingLimitExceeded(Exception):
    """The club has reached the competition registration limit."""


class InsufficientPoints(Exception):
    """The club cannot afford the requested spots."""


def _json_from_file(filename, key):
    """Helper method - loads JSON from 'filename' and return whatever is at the 'key'"""
    filepath = Path(__file__).parent / DATA_FOLDER / filename
    with open(filepath) as fp:
        data = json.load(fp)
        return data[key]


def get_clubs():
    """Load clubs from JSON"""
    return _json_from_file("clubs.json", "clubs")


def get_competitions():
    """Load competitions from JSON"""
    return _json_from_file("competitions.json", "competitions")


def register_spots(email, competition, spots):
    """Record a club's spots without exceeding its competition limit."""
    filepath = Path(__file__).parent / DATA_FOLDER / "clubs.json"
    with FileLock(f"{filepath}.lock", timeout=10):
        with filepath.open(encoding="utf-8") as fp:
            data = json.load(fp)

        club = next(club for club in data["clubs"] if club["email"] == email)
        bookings = club.setdefault("bookings", {})
        total = bookings.get(competition, 0) + spots
        if total > 12:
            raise BookingLimitExceeded
        if spots > int(club["points"]):
            raise InsufficientPoints

        bookings[competition] = total
        club["points"] = str(int(club["points"]) - spots)
        fd, temp_path = tempfile.mkstemp(dir=filepath.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fp:
                json.dump(data, fp, indent=4)
            os.replace(temp_path, filepath)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
        return club
