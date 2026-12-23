import os
import subprocess
import sys
from pathlib import Path

from app.celery.celery_app import celery_app


SCRAPPER_DIR = Path(__file__).resolve().parents[2] / "scraper"

# Spiders that can be run through the API and Celery.
ALLOWED_SPIDERS = frozenset({
    "gadgetbyte",
    "hukut",
    "yantra",
    "mobilemandu",
})

# A hung browser must not hold a worker forever.
SCRAPER_TIMEOUT_SECONDS = int(os.getenv("SCRAPER_TIMEOUT_SECONDS", "1800"))


@celery_app.task(name="scraper.run_spider", bind=True)
def run_spider_job(self, spider_name: str, category: str = "mobiles", brand: str = "samsung"):
    if spider_name not in ALLOWED_SPIDERS:
        raise ValueError(f"Unknown spider: {spider_name}")

    command = [
        sys.executable,
        "-m",
        "scrapy",
        "crawl",
        spider_name,
        "-a",
        f"category={category}",
        "-a",
        f"brand={brand}",
    ]

    try:
        result = subprocess.run(
            command,
            cwd=SCRAPPER_DIR,
            capture_output=True,
            text=True,
            timeout=SCRAPER_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise Exception(
            f"Scrapy spider {spider_name} timed out after {SCRAPER_TIMEOUT_SECONDS}s"
        ) from exc

    if result.returncode != 0:
        error_message = result.stderr[-4000:]
        raise Exception(f"Scrapy spider failed with error: {error_message}")

    # The cache is cleared by the Scrapy pipeline when the spider closes,
    # so it happens for every run (Celery, API, GitHub Actions or manual).

    return {
        "message": f"Scraper {spider_name} triggered successfully",
        "spider_name": spider_name,
        "category": category,
        "brand": brand,
        "returncode": result.returncode,
        "stdout": result.stdout[-2000:],
        "stderr": result.stderr[-2000:],
    }
