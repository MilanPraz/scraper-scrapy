from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from price_comparison_nepal.pipelines import SaveProductToDatabasePipeline


def item(**overrides):
    data = {
        "store": "GadgetByte Nepal",
        "category": "Mobiles",
        "brand": "Samsung",
        "model_name": "Samsung Galaxy A55",
        "variant": "8GB/128GB",
        "ram": "8GB",
        "storage": "128GB",
        "price": 50000.0,
        "price_text": "Rs. 50,000",
        "price_type": "exact",
        "currency": "NPR",
        # GadgetByte rowspan rows share the first row's link.
        "product_url": "https://example.com/samsung-a55",
        "source_url": "https://example.com/samsung-mobiles",
        "in_stock": None,
        "scraped_at": datetime.now(timezone.utc),
    }
    data.update(overrides)
    return data


def rows(sync_engine):
    with sync_engine.connect() as conn:
        return conn.execute(
            text("SELECT model_name, variant, price FROM products ORDER BY model_name, variant NULLS FIRST")
        ).all()


def test_variants_sharing_a_url_are_all_saved(sync_engine, fake_redis):
    pipeline = SaveProductToDatabasePipeline()
    pipeline.process_item(item(variant="8GB/128GB", price=50000.0))
    pipeline.process_item(item(variant="8GB/256GB", price=55000.0))
    # A different model on a page without its own link.
    pipeline.process_item(item(model_name="Samsung Galaxy A35", variant="6GB/128GB", price=40000.0))

    assert rows(sync_engine) == [
        ("Samsung Galaxy A35", "6GB/128GB", 40000.0),
        ("Samsung Galaxy A55", "8GB/128GB", 50000.0),
        ("Samsung Galaxy A55", "8GB/256GB", 55000.0),
    ]


def test_rescrape_updates_in_place(sync_engine, fake_redis):
    pipeline = SaveProductToDatabasePipeline()
    pipeline.process_item(item(variant="8GB/128GB", price=50000.0))
    pipeline.process_item(item(variant="8GB/128GB", price=47000.0))
    # variant=None (Hukut, Mobilemandu) must also match on re-scrape.
    pipeline.process_item(item(variant=None, price_type="starting", price=30000.0))
    pipeline.process_item(item(variant=None, price_type="starting", price=29000.0))

    assert rows(sync_engine) == [
        ("Samsung Galaxy A55", None, 29000.0),
        ("Samsung Galaxy A55", "8GB/128GB", 47000.0),
    ]


def test_database_rejects_duplicate_offers(sync_engine):
    insert = text(
        "INSERT INTO products (id, store, category, brand, model_name, variant, currency,"
        " product_url, source_url, in_stock, created_at, updated_at)"
        " VALUES (gen_random_uuid(), 's', 'c', 'b', 'm', NULL, 'NPR', 'u', 'u', true, now(), now())"
    )
    with sync_engine.begin() as conn:
        conn.execute(insert)
    with pytest.raises(IntegrityError):
        with sync_engine.begin() as conn:
            conn.execute(insert)


def test_close_spider_clears_product_and_suggestion_caches(fake_redis):
    fake_redis.set("products:list:abc", "1")
    fake_redis.set("suggestions:list:def", "1")
    fake_redis.set("unrelated", "1")

    SaveProductToDatabasePipeline().close_spider()

    assert fake_redis.keys("*") == ["unrelated"]


def test_cache_clear_survives_unreachable_redis():
    from app.redis.sync_cache import clear_all_product_caches

    assert clear_all_product_caches("redis://localhost:1/0") is False
