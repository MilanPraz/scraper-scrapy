import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.utils.time import to_aware_utc

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_to_aware_utc():
    naive = datetime(2026, 1, 1, 12, 0)
    assert to_aware_utc(naive) == datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    nepal = timezone(timedelta(hours=5, minutes=45))
    converted = to_aware_utc(datetime(2026, 1, 1, 17, 45, tzinfo=nepal))
    assert converted == datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    assert converted.tzinfo == timezone.utc

    assert to_aware_utc(None).tzinfo == timezone.utc
    assert to_aware_utc("2026-01-01").tzinfo == timezone.utc


def test_api_does_not_import_the_scraper():
    """The API must start without DATABASE_URL_SYNC or the Scrapy project."""
    code = (
        "import sys, app.main; "
        "bad = [m for m in sys.modules if m.startswith(('scraper', 'price_comparison_nepal', 'scrapy')) "
        "or m == 'app.database.sync_db']; "
        "assert not bad, bad"
    )
    env = {**os.environ, "DATABASE_URL_SYNC": ""}
    result = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_spider_task_times_out(monkeypatch):
    import app.tasks.scrape_tasks as tasks

    def hang(*args, **kwargs):
        assert kwargs["timeout"] == tasks.SCRAPER_TIMEOUT_SECONDS
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(tasks.subprocess, "run", hang)
    with pytest.raises(Exception, match="timed out"):
        tasks.run_spider_job.run("hukut", "mobiles", "all")


def test_spider_task_rejects_unknown_spider(monkeypatch):
    import app.tasks.scrape_tasks as tasks

    monkeypatch.setattr(tasks.subprocess, "run", lambda *a, **k: pytest.fail("should not run"))
    with pytest.raises(ValueError):
        tasks.run_spider_job.run("rm -rf", "mobiles", "all")


def test_spider_task_success(monkeypatch):
    import app.tasks.scrape_tasks as tasks

    monkeypatch.setattr(tasks.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="ok", stderr=""))
    assert tasks.run_spider_job.run("mobilemandu", "mobiles", "all")["returncode"] == 0


def test_every_scheduled_spider_is_allowed():
    from app.celery.celery_app import celery_app
    from app.tasks.scrape_tasks import ALLOWED_SPIDERS

    for name, entry in celery_app.conf.beat_schedule.items():
        assert entry["args"][0] in ALLOWED_SPIDERS, name
        assert "5-minutes" not in name
