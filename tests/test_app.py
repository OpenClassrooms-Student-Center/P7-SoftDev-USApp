from datetime import date, datetime

import pytest
from flask import request

import server
from server import app


def test_homepage():
    """Test the homepage works (HTTP status 200 OK)"""
    with app.test_client() as c:
        resp = c.get("/")
        assert resp.status_code == 200


def test_login():
    """Tests a login action"""
    with app.test_client() as c:
        resp = c.post(
            "/login", data={"email": "john@simplylift.co"}, follow_redirects=True
        )
        # We should be redirected to the summary page
        assert request.path == "/summary"
        # The status code should be 200 OK
        assert resp.status_code == 200
        # The email of the user logged in is displayed on the page
        assert "john@simplylift.co" in resp.data.decode()


def test_booking_past_competition_is_forbidden():
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        response = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "1"}
        )

        assert response.status_code == 403
        assert b"competition date has already passed" in response.data


def test_past_competition_booking_page_is_forbidden():
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        response = c.get("/book/Spring Festival")

        assert response.status_code == 403
        assert b"competition date has already passed" in response.data


@pytest.fixture
def frozen_booking_clock(monkeypatch):
    class FrozenDate(date):
        @classmethod
        def today(cls):
            return cls(2030, 6, 15)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 6, 15, 12, 0)

    monkeypatch.setattr(server, "date", FrozenDate, raising=False)
    monkeypatch.setattr(server, "datetime", FrozenDateTime)


def test_booking_competition_that_started_today_is_forbidden(
    monkeypatch, frozen_booking_clock
):
    monkeypatch.setattr(
        server,
        "get_competitions",
        lambda: [
            {
                "name": "Spring Festival",
                "date": "2030-06-15 11:59:59",
                "spotsAvailable": "25",
            }
        ],
    )

    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        response = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "1"}
        )

        assert response.status_code == 403
        assert b"competition date has already passed" in response.data


@pytest.mark.parametrize(
    ("start", "expected_status"),
    [
        ("2030-06-15 12:00:00", 403),
        ("2030-06-15 12:00:01", 200),
    ],
)
def test_booking_start_time_boundary(
    monkeypatch, frozen_booking_clock, start, expected_status
):
    monkeypatch.setattr(
        server,
        "get_competitions",
        lambda: [
            {"name": "Spring Festival", "date": start, "spotsAvailable": "25"}
        ],
    )
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        page = c.get("/book/Spring Festival")
        booking = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "1"}
        )

        assert page.status_code == expected_status
        assert booking.status_code == expected_status
