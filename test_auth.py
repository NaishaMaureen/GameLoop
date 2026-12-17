def test_management_pages_require_login(client):
    response = client.get("/customers/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_health_does_not_require_login(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["database"] == "connected"


def test_wrong_password_is_rejected(client, admin):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "not-the-password"},
    )
    assert response.status_code == 200
    assert b"not recognised" in response.data


def test_logout_clears_the_session(logged_in):
    response = logged_in.post("/logout", follow_redirects=True)
    assert response.status_code == 200
    assert b"Administrator sign in" in response.data
    blocked = logged_in.get("/rentals/")
    assert blocked.status_code == 302
