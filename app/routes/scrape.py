
from fastapi import APIRouter, Depends, HTTPException, Request
from app.celery.celery_app import celery_app
from app.tasks.scrape_tasks import ALLOWED_SPIDERS, SCRAPPER_DIR, run_spider_job
from app.limiter.rate_limiter import limiter
from app.security import require_admin_key

router = APIRouter(prefix="/scrape",tags=['scraping'],dependencies=[Depends(require_admin_key)])


@router.post('/{spider_name}')
@limiter.limit("3/minute")
async def trigger_scrapper(
    request:Request,
    spider_name:str,
    category:str="mobiles",
    brand:str="samsung"
):
    if spider_name not in ALLOWED_SPIDERS:
        raise HTTPException(status_code=404,detail=f"Scraper {spider_name} not found")
    
    if not SCRAPPER_DIR.exists():
        raise HTTPException(status_code=500,detail=f"Scraper directory {SCRAPPER_DIR} not found")
    
    # Trigger the Celery task to run the spider
    task = run_spider_job.delay(
        spider_name=spider_name,
        category=category,
        brand=brand
    )

    return {
        "message":f" Scraper {spider_name} job Queued!",
        "task_id":task.id,
        "spider_name":spider_name,
        "category":category,
        "brand":brand,
    }


@router.get("/jobs/{task_id}")
async def get_scraper_job_status(task_id:str):
    task_result = celery_app.AsyncResult(task_id)

    response= {
        "task_id":task_id,
        "status":task_result.status,
    }

    if task_result.successful():
        response["result"]=task_result.result

    elif task_result.failed():
        response["error"]=str(task_result.result)

    return response