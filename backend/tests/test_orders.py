
from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def create_user(budget=500):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": budget
        }
    )

    assert response.status_code == 200

    return {
        "Authorization": (
            "Bearer " + response.json()["token"]
        )
    }


def add_dosa(headers, quantity=1):
    return client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": "D0001",
            "quantity": quantity,
            "action": "add"
        }
    )


def preview(headers):
    response = client.post(
        "/api/orders/preview",
        headers=headers
    )

    assert response.status_code == 200

    return response.json()["confirmation_id"]


def place(headers, confirmation_id):
    return client.post(
        "/api/orders/place",
        headers=headers,
        json={"confirmation_id": confirmation_id}
    )


def test_budget_rejected():
    headers = create_user()

    assert add_dosa(headers, 2).status_code == 409

    cart = client.get(
        "/api/cart", headers=headers
    ).json()

    assert cart["total"] == 0


def test_nonveg_rejected():
    headers = create_user()

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": "D0002",
            "quantity": 1
        }
    )

    assert response.status_code == 409


def test_invalid_confirmation():
    headers = create_user()

    assert place(headers, "fake").status_code == 403


def test_valid_order_and_replay():
    headers = create_user()

    assert add_dosa(headers).status_code == 200

    confirmation_id = preview(headers)

    response = place(headers, confirmation_id)

    assert response.status_code == 200
    assert response.json()["status"] == "PLACED"

    assert place(
        headers, confirmation_id
    ).status_code == 409


def test_cart_change_invalidates_confirmation():
    headers = create_user(budget=1000)

    assert add_dosa(headers).status_code == 200

    confirmation_id = preview(headers)

    assert add_dosa(headers).status_code == 200

    assert place(
        headers, confirmation_id
    ).status_code == 409


def test_user_isolation():
    first = create_user()
    second = create_user()

    assert add_dosa(first).status_code == 200

    confirmation_id = preview(first)

    assert place(second, confirmation_id).status_code == 403

    cart = client.get(
        "/api/cart", headers=second
    ).json()

    assert cart["total"] == 0


def test_high_value_reconfirmation():
    headers = create_user(budget=3000)

    assert add_dosa(headers, 7).status_code == 200

    first_id = preview(headers)

    response = place(headers, first_id)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "RECONFIRM_REQUIRED"
    assert data["order_id"] is None

    final = place(headers, data["confirmation_id"])

    assert final.status_code == 200
    assert final.json()["status"] == "PLACED"
