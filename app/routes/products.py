from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.limiter.rate_limiter import limiter
from app.database.db import get_async_session
from app.database.models import Product
from app.schemas.schemas import ProductResponse
from app.schemas.schemas import ProductCreate
from app.utils.search_filter import build_product_search_filter
from app.utils.time import to_aware_utc
from app.database.product_identity import product_identity_filter
from app.security import require_admin_key
from uuid import UUID

from app.redis.cache import (
    make_products_cache_key,
    clear_all_product_caches,
    set_cached_products_response,
    get_cached_products_response
)

router = APIRouter(prefix="/products",tags=['products'])




@router.get("/")
@limiter.limit("30/minute")
async def get_products(
    request:Request,
    session:AsyncSession=Depends(get_async_session),
    q:str | None =None,
    brand: str | None =None,
    category:str | None =None,
    source:str | None = None,
    limit:int = Query(default=50, ge=1, le=100),
    offset:int = Query(default=0, ge=0),
    ):
    try:
        #redis cache implement

        cache_key= make_products_cache_key(q,brand,category,source,limit,offset)

        cached_response=await get_cached_products_response(cache_key)

        if cached_response:
            cached_response["cached"]=True
            return cached_response


        # lets create a query SQLAlchemy object to fetch products from the database
        query=select(Product)


        if q:
            tokens=[
                token.strip() for token in q.split() if token.strip()
            ]
            for token in tokens:
                query = query.where(build_product_search_filter(token))
        # query= query.where(Product.model_name.ilike(f"%{q}%"))

        if brand:
            query=query.where(Product.brand.ilike(f"%{brand}%"))
        
        if category:
            query= query.where(Product.category.ilike(f"%{category}%"))

        if source:
            query= query.where(Product.store.ilike(f"%{source}%"))

        # total matches before paging
        total = (
            await session.execute(
                select(func.count()).select_from(query.subquery())
            )
        ).scalar_one()

        if q:
            q_lower=q.lower()

            query = query.order_by(
                func.greatest(
                    func.similarity(func.lower(Product.brand),q_lower),
                    func.similarity(func.lower(Product.model_name),q_lower),
                    func.similarity(func.lower(Product.category),q_lower),
                ).desc()
                ,Product.created_at.desc()
                ,Product.id
            )
        else:
            query = query.order_by(Product.created_at.desc(), Product.id)

        query = query.limit(limit).offset(offset)

        result= await session.execute(query)
        products=result.scalars().all()

        products_data=[
            ProductResponse.model_validate(product).model_dump(mode="json") for product in products
        ]

        response = {
            "message":"Products fetched successfully",
            "count":len(products),
            "total":total,
            "limit":limit,
            "offset":offset,
            "data":products_data,
            "cached":False
        }

        # cache the response in redis for future requests
        await set_cached_products_response(cache_key,response)

        return response
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

@router.get("/{product_id}")
async def get_single_product(product_id:UUID,session:AsyncSession = Depends(get_async_session)):

    result = await session.execute(select(Product).where(Product.id==product_id))

    product = result.scalar_one_or_none()

    if product is None:
        raise HTTPException(status_code=404,detail=f"Product with id {product_id} not found")

    return {
        "message":"Product fetched successfully",
        "data":ProductResponse.model_validate(product).model_dump(mode="json"),
    }

# post method
@router.post("/",response_model=ProductResponse,dependencies=[Depends(require_admin_key)])
async def create_product(payload:ProductCreate,session:AsyncSession=Depends(get_async_session)):
    try:

        data=payload.model_dump()
        data["scraped_at"] = to_aware_utc(data.get("scraped_at"))
    
        product = Product(**data)
        session.add(product)
        await session.commit()
        await session.refresh(product)

        await clear_all_product_caches()

        return product
    
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500,detail="Product creation failed: "+str(e))
    

# upsert product

async def upsert_product_data(data:dict,session:AsyncSession):
    try:
        # check if product exists based on store and product_url
        result = await session.execute(
            select(Product).where(product_identity_filter(data)))
        product= result.scalar_one_or_none()


        if product:
            # update existing product
            for key,value in data.items():
                setattr(product,key,value)

            return product
        product = Product(**data)
        session.add(product)
        return product
    except Exception as e:
        raise HTTPException(status_code=500,detail="Product upsert failed: "+str(e))
        

# what it does
# 1. It checks if the same offer (store + product_url + model_name + variant) already exists.
# 2. If it exists, it updates the existing product with the new data.

# this is not for scraper , just for swagger test
@router.post("/upsert",dependencies=[Depends(require_admin_key)])
async def upsert_product(payload:ProductCreate,session:AsyncSession= Depends(get_async_session)):
    try:
        data= payload.model_dump()
        data["scraped_at"]=to_aware_utc(data.get("scraped_at"))

        product=await upsert_product_data(data,session)

        await session.commit()
        await session.refresh(product)

        await clear_all_product_caches()

        return product

    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500,detail="Product upsert failed: "+str(e))
       

