from dotenv import load_dotenv

load_dotenv()
from app.core.telemetry import setup_telemetry
from fastapi import FastAPI
from app.routers import ai_routes, task_routes, auth_routes, user_routes
from app.database import engine, Base
from app.models.task_model import Task
from app.models.user_model import User
from app.models.refresh_token_model import RefreshToken
# cors middleware
from fastapi.middleware.cors import CORSMiddleware
from app.middlewares.logger import RequestTimingMiddleware
from contextlib import asynccontextmanager
import logging
from redis import Redis
from redis.exceptions import RedisError
from app.config import settings

Base.metadata.create_all(bind=engine)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):

    redis_client = Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        health_check_interval=30
    )

    try:
        redis_client.ping()
        logger.info("Redis connected successfully")

    except RedisError:
        logger.warning(
            "Redis unavailable. Cache will be bypassed."
        )

    app.state.redis = redis_client

    yield

    redis_client.close()
    logger.info("Redis connection closed")

app = FastAPI(lifespan=lifespan)

app.include_router(task_routes.router)
app.include_router(auth_routes.router)
app.include_router(user_routes.router)
app.include_router(ai_routes.router)

app.add_middleware(
    RequestTimingMiddleware
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


#Observability
tracer_provider, meter_provider = setup_telemetry(
    app,
    db_engine=engine
)