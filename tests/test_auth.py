"""Authentication and role-based access control tests."""


def test_register_login_and_rbac(client):
    """Verify registration, login, and 403 enforcement on admin-only routes."""
    resp = client.post(
        "/register",
        data={
            "full_name": "Kiran Test",
            "username": "kiran",
            "email": "kiran@test.local",
            "phone": "9876501234",
            "password": "password123",
            "confirm_password": "password123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    # Login as standard user
    login_resp = client.post(
        "/login",
        data={"username": "kiran", "password": "password123"},
        follow_redirects=True,
    )
    assert b"Operations Dashboard" in login_resp.data

    # Standard user blocked from admin-only vehicle entry & analytics
    assert client.get("/vehicle-entry").status_code == 403
    assert client.get("/analytics").status_code == 403
    assert client.get("/users").status_code == 403

    # Logout and login as admin (also verify case-insensitive username & health endpoint)
    client.get("/logout", follow_redirects=True)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    admin_resp = client.post(
        "/login",
        data={"username": "Admin", "password": "admin123"},
        follow_redirects=True,
    )
    assert admin_resp.status_code == 200
    assert b"Parking Management System" in admin_resp.data
    assert client.get("/analytics").status_code == 200
