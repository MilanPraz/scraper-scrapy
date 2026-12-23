from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import products
from app.routes import scrape
from app.routes import suggestions

# slowapi
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
# from slowapi import _rate_limit_exceeded_handler
from app.limiter.rate_limiter import limiter ,rate_limit_exceeded_handler



# The schema is managed by Alembic (`alembic upgrade head`), not at startup.
app = FastAPI()

app.state.limiter=limiter


app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        'http://localhost:3000',
        'https://kati-ho.vercel.app',
        'https://katiho.milanprajapati.com.np'
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SlowAPIMiddleware
)
# include the routers for products
app.include_router(products.router,prefix="/api")
app.include_router(suggestions.router,prefix="/api")
app.include_router(scrape.router,prefix="/api")

@app.get("/")
def root():
    return {
        "message":"Hello World!"
    }