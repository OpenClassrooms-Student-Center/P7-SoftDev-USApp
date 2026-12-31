from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from flask import request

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

def test_clubs_booking_more_than_12_spots_is_rejected():
    """A club trying to book more than 12 spots should be rejected."""
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"}, follow_redirects=True)
        resp = c.post(
            "/book",
            data={"competition": "Spring Festival", "spots": "13"},
            follow_redirects=True,
        )
        # The status code should indicate a forbidden action (403)
        assert resp.status_code == 403
        # The response should indicate an error (flash message)
        assert b"Something went wrong-please try again" in resp.data


def test_booking_limit_is_cumulative_across_logins():
    with app.test_client() as first_client:
        first_client.post("/login", data={"email": "john@simplylift.co"})
        first_booking = first_client.post(
            "/book", data={"competition": "Spring Festival", "spots": "8"}
        )
        assert first_booking.status_code == 200

    with app.test_client() as second_client:
        second_client.post("/login", data={"email": "john@simplylift.co"})
        second_booking = second_client.post(
            "/book", data={"competition": "Spring Festival", "spots": "5"}
        )
        assert second_booking.status_code == 403
        assert b"registration limit" in second_booking.data


def test_booking_deducts_points_across_logins():
    with app.test_client() as first_client:
        first_client.post("/login", data={"email": "john@simplylift.co"})
        response = first_client.post(
            "/book", data={"competition": "Spring Festival", "spots": "8"}
        )
        assert response.status_code == 200
        assert b"Points available: 5" in response.data

    with app.test_client() as second_client:
        response = second_client.post(
            "/login", data={"email": "john@simplylift.co"}, follow_redirects=True
        )
        assert b"Points available: 5" in response.data


def test_negative_spots_cannot_increase_points_or_bypass_the_limit():
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        response = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "-1"}
        )
        assert response.status_code == 400

        response = c.get("/summary")
        assert b"Points available: 13" in response.data


def test_booking_cannot_spend_more_points_than_available():
    with app.test_client() as c:
        c.post("/login", data={"email": "admin@irontemple.com"})
        response = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "5"}
        )
        assert response.status_code == 403
        assert b"not have enough points" in response.data
        assert b"Points available: 4" in c.get("/summary").data


def test_summary_shows_points_spent_in_another_session():
    with app.test_client() as first_client:
        first_client.post("/login", data={"email": "john@simplylift.co"})
        with app.test_client() as second_client:
            second_client.post("/login", data={"email": "john@simplylift.co"})
            response = second_client.post(
                "/book", data={"competition": "Spring Festival", "spots": "8"}
            )
            assert response.status_code == 200

        assert b"Points available: 5" in first_client.get("/summary").data


def test_limit_is_per_club_and_competition():
    with app.test_client() as c:
        c.post("/login", data={"email": "john@simplylift.co"})
        for spots, expected in [(8, 200), (5, 403), (4, 200), (1, 403)]:
            response = c.post(
                "/book", data={"competition": "Spring Festival", "spots": str(spots)}
            )
            assert response.status_code == expected

        response = c.post(
            "/book", data={"competition": "Fall Classic", "spots": "1"}
        )
        assert response.status_code == 200
        assert b"Points available: 0" in response.data

    with app.test_client() as c:
        c.post("/login", data={"email": "admin@irontemple.com"})
        response = c.post(
            "/book", data={"competition": "Spring Festival", "spots": "4"}
        )
        assert response.status_code == 200


def test_concurrent_bookings_cannot_exceed_the_limit():
    barrier = Barrier(2)

    def book():
        with app.test_client() as c:
            c.post("/login", data={"email": "john@simplylift.co"})
            barrier.wait(timeout=10)
            return c.post(
                "/book", data={"competition": "Spring Festival", "spots": "7"}
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        booking_futures = [executor.submit(book) for _ in range(2)]
        booking_statuses = [future.result() for future in booking_futures]

    assert sorted(booking_statuses) == [200, 403]
    with app.test_client() as c:
        response = c.post(
            "/login", data={"email": "john@simplylift.co"}, follow_redirects=True
        )
        assert b"Points available: 6" in response.data