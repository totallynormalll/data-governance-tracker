"""Тесты аутентификации."""


def test_login_page_opens(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Вход" in response.get_data(as_text=True)


def test_invalid_password_rejected(client, seeded, login):
    response = login("owner", "wrong-password")
    assert response.status_code == 200
    assert "Неверный логин или пароль" in response.get_data(as_text=True)


def test_successful_login_opens_dashboard(client, seeded, login):
    response = login("owner", "owner123")
    assert response.status_code == 200
    assert "Панель управления данными" in response.get_data(as_text=True)


def test_inactive_user_cannot_login(client, seeded, login):
    response = login("inactive", "inactive123")
    assert "Неверный логин или пароль" in response.get_data(as_text=True)


def test_logout(client, seeded, login):
    login("owner", "owner123")
    response = client.post("/logout", follow_redirects=True)
    assert "Вы вышли из системы" in response.get_data(as_text=True)


def test_anonymous_is_redirected_to_login(client):
    response = client.get("/assets/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
