from unittest.mock import MagicMock

import pytest

from tests.conftest import ADMIN_HEADERS, product_payload

WRITE_REQUESTS = [
    ("post", "/api/products/", {"json": product_payload()}),
    ("post", "/api/products/upsert", {"json": product_payload()}),
    ("post", "/api/scrape/hukut", {}),
    ("get", "/api/scrape/jobs/some-task-id", {}),
]


@pytest.mark.parametrize("method,url,kwargs", WRITE_REQUESTS)
def test_admin_endpoints_need_key(client, method, url, kwargs):
    assert getattr(client, method)(url, **kwargs).status_code == 401
    assert getattr(client, method)(url, headers={"X-API-Key": "wrong"}, **kwargs).status_code == 401


@pytest.mark.parametrize("method,url,kwargs", WRITE_REQUESTS)
def test_admin_endpoints_disabled_without_configured_key(client, monkeypatch, method, url, kwargs):
    monkeypatch.delenv("ADMIN_API_KEY")
    assert getattr(client, method)(url, headers=ADMIN_HEADERS, **kwargs).status_code == 503


def test_read_endpoints_stay_public(client):
    assert client.get("/api/products/").status_code == 200
    assert client.get("/api/suggestions/", params={"q": "a"}).status_code == 200


def test_scrape_trigger_queues_job(client, monkeypatch):
    import app.routes.scrape as scrape

    fake_task = MagicMock()
    fake_task.delay.return_value.id = "task-123"
    monkeypatch.setattr(scrape, "run_spider_job", fake_task)

    response = client.post("/api/scrape/mobilemandu", params={"brand": "all"}, headers=ADMIN_HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["task_id"] == "task-123"
    fake_task.delay.assert_called_once_with(spider_name="mobilemandu", category="mobiles", brand="all")


def test_scrape_unknown_spider_404(client):
    assert client.post("/api/scrape/nope", headers=ADMIN_HEADERS).status_code == 404
