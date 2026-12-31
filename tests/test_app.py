"""Tests for the GUDLFT Flask application."""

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


def test_login_with_unregistered_email():
    """An unregistered email receives a clear 401 response."""
    with app.test_client() as c:
        resp = c.post("/login", data={"email": "unknown@example.com"})

        assert resp.status_code == 401
        assert b"This email is not registered to a club." in resp.data
        

def test_club_registering_with_not_enough_points_is_rejected():
    """A club trying to register for a competition without enough points should be rejected"""
    with app.test_client() as c:
        # First, log in with a club that has limited points
        c.post("/login", data={"email": "john@simplylift.co"}, follow_redirects=True)
        # Attempt to book more spots than available points
        resp = c.post(
            "/book",
            data={"competition": "Spring Festival", "spots": "100"},
            follow_redirects=True,
        )
        assert resp.status_code == 403
        # The response should indicate an error (flash message)
        assert b"Something went wrong-please try again" in resp.data
