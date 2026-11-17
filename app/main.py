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
Base.metadata.create_all(bind=engine)

app = FastAPI()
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

app.include_router(task_routes.router)
app.include_router(auth_routes.router)
app.include_router(user_routes.router)
app.include_router(ai_routes.router)

#Observability
tracer_provider, meter_provider = setup_telemetry(
    app,
    db_engine=engine
)