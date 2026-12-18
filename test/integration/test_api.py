def test_order_flow(client, data):
    body = {
        "customer_id": data.customer_id,
        "address_id": data.address_id,
        "restaurant_id": data.restaurant_id,
        "items": {str(data.pizza_id): 1},
        "payment_method": "card",
    }
    created = client.post("/orders", json=body)
    assert created.status_code == 201
    order_id = created.json()["order_id"]
    assert created.json()["payment"]["amount"] == "260.00"

    url = f"/orders/{order_id}"
    assert client.patch(f"{url}/status", json={"status": "cooking"}).status_code == 200
    courier = {"courier_id": data.courier_ids[0]}
    assert client.post(f"{url}/courier", json=courier).json()["status"] == "delivering"
    assert client.patch(f"{url}/status", json={"status": "delivered"}).status_code == 200
    assert client.get(url).json()["status"] == "delivered"
    assert client.delete(url).status_code == 409

    listed = client.get(f"/customers/{data.customer_id}/orders", params={"status": "delivered"})
    assert [row["order_id"] for row in listed.json()] == [order_id]


def test_customer_endpoints(client, data):
    body = {"full_name": "Іван", "phone": "+380000000009", "street": "Садова", "building": "7"}
    created = client.post("/customers", json=body)
    assert created.status_code == 201
    url = f"/customers/{created.json()['customer_id']}"
    assert client.get(url).json()["addresses"][0]["street"] == "Садова"
    assert client.post("/customers", json=body).status_code == 409
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_menu_and_errors(client, data):
    assert len(client.get("/dishes", params={"limit": 2}).json()) == 2
    assert client.get("/dishes", params={"limit": 0}).status_code == 422
    url = f"/dishes/{data.pizza_id}/price"
    assert client.patch(url, json={"price": "210", "version": 1}).json()["version"] == 2
    assert client.patch(url, json={"price": "190", "version": 1}).status_code == 409
    bad = client.post(
        "/customers", json={"full_name": "І", "phone": "1", "street": "С", "building": "1"}
    )
    assert bad.status_code == 400
    assert "Телефон" in bad.json()["error"]


def test_analytics_endpoints(client, data):
    for name in ("monthly-revenue", "top-dishes", "courier-speed"):
        assert client.get(f"/analytics/{name}").json() == []
