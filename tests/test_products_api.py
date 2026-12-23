from tests.conftest import ADMIN_HEADERS, product_payload


def create(client, **overrides):
    response = client.post("/api/products/", json=product_payload(**overrides), headers=ADMIN_HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


def test_list_is_paginated_with_total(client):
    for i in range(5):
        create(client, product_url=f"https://example.com/p{i}", model_name=f"Samsung Galaxy A{i}")

    first = client.get("/api/products/", params={"limit": 2}).json()
    assert first["count"] == 2
    assert first["total"] == 5
    assert (first["limit"], first["offset"]) == (2, 0)

    last = client.get("/api/products/", params={"limit": 2, "offset": 4}).json()
    assert last["count"] == 1

    ids = set()
    for offset in (0, 2, 4):
        page = client.get("/api/products/", params={"limit": 2, "offset": offset}).json()
        ids |= {p["id"] for p in page["data"]}
    assert len(ids) == 5, "pages overlap or skip rows"


def test_default_limit_and_bounds(client):
    assert client.get("/api/products/").json()["limit"] == 50
    assert client.get("/api/products/", params={"limit": 101}).status_code == 422
    assert client.get("/api/products/", params={"limit": 0}).status_code == 422
    assert client.get("/api/products/", params={"offset": -1}).status_code == 422


def test_pages_are_cached_separately(client):
    for i in range(3):
        create(client, product_url=f"https://example.com/p{i}")

    page1 = client.get("/api/products/", params={"limit": 1}).json()
    page2 = client.get("/api/products/", params={"limit": 1, "offset": 1}).json()
    assert page1["cached"] is False and page2["cached"] is False
    assert page1["data"][0]["id"] != page2["data"][0]["id"]

    again = client.get("/api/products/", params={"limit": 1}).json()
    assert again["cached"] is True
    assert again["data"] == page1["data"]


def test_write_clears_cached_lists(client):
    create(client, product_url="https://example.com/one")
    assert client.get("/api/products/").json()["total"] == 1
    assert client.get("/api/products/").json()["cached"] is True

    create(client, product_url="https://example.com/two")
    fresh = client.get("/api/products/").json()
    assert fresh["cached"] is False
    assert fresh["total"] == 2


def test_fuzzy_search_with_pg_trgm(client):
    create(client)
    create(client, brand="Apple", model_name="iPhone 15", product_url="https://example.com/iphone")

    result = client.get("/api/products/", params={"q": "samsng"}).json()
    assert [p["brand"] for p in result["data"]] == ["Samsung"]


def test_single_product_returns_all_fields(client):
    created = create(client)

    data = client.get(f"/api/products/{created['id']}").json()["data"]
    assert data["image_url"] == "https://example.com/a55.jpg"
    assert data["discounted_price"] == 48000.0
    assert data["id"] == created["id"]


def test_single_product_404(client):
    response = client.get("/api/products/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_upsert_keeps_variants_on_same_url_apart(client):
    url = "https://example.com/samsung-a55"
    for variant, price in (("8GB/128GB", 50000.0), ("8GB/256GB", 55000.0)):
        r = client.post("/api/products/upsert", json=product_payload(variant=variant, price=price, product_url=url), headers=ADMIN_HEADERS)
        assert r.status_code == 200, r.text

    # Same offer again: updates in place.
    r = client.post("/api/products/upsert", json=product_payload(variant="8GB/128GB", price=49000.0, product_url=url), headers=ADMIN_HEADERS)
    assert r.status_code == 200

    rows = client.get("/api/products/").json()["data"]
    assert sorted((p["variant"], p["price"]) for p in rows) == [
        ("8GB/128GB", 49000.0),
        ("8GB/256GB", 55000.0),
    ]


def test_suggestions_still_work(client):
    create(client)
    data = client.get("/api/suggestions/", params={"q": "galaxy"}).json()
    assert data["count"] == 1
    assert data["data"][0]["label"] == "Samsung Galaxy A55"
