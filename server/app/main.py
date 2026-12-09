from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.config import get_settings
from app.database import engine, get_db
from routes.auth_routes import router as auth_router, users_router
from routes.repository_routes import router as repository_router
from routes.github_routes import router as github_router
from routes.job_routes import router as job_router
from routes.analysis_routes import router as analysis_router
from routes.report_routes import router as report_router
from routes.review_routes import router as review_router
from routes.admin_routes import router as admin_router
from routes.public_routes import router as public_router
from routes.opportunity_routes import router as opportunity_router
from routes.notification_routes import router as notification_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as exc:
        raise RuntimeError(
            "Database connectivity failed. Check DATABASE_URL and database availability."
        ) from exc
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(
    opportunity_router,
    prefix=f"{settings.api_v1_prefix}/opportunities",
    tags=["opportunities"],
)
app.include_router(
    notification_router,
    prefix=f"{settings.api_v1_prefix}/notifications",
    tags=["notifications"],
)
app.include_router(
    public_router,
    prefix=f"{settings.api_v1_prefix}/public",
    tags=["public"],
)
app.include_router(
    auth_router,
    prefix=f"{settings.api_v1_prefix}/auth",
    tags=["auth"],
)
app.include_router(
    users_router,
    prefix=f"{settings.api_v1_prefix}/users",
    tags=["users"],
)
app.include_router(
    repository_router,
    prefix=f"{settings.api_v1_prefix}/repositories",
    tags=["repositories"],
)
app.include_router(
    github_router,
    prefix=f"{settings.api_v1_prefix}/repositories",
    tags=["github"],
)
app.include_router(
    job_router,
    prefix=f"{settings.api_v1_prefix}/jobs",
    tags=["jobs"],
)
app.include_router(
    analysis_router,
    prefix=f"{settings.api_v1_prefix}/analysis",
    tags=["analysis"],
)
app.include_router(
    report_router,
    prefix=f"{settings.api_v1_prefix}/reports",
    tags=["reports"],
)
app.include_router(
    review_router,
    prefix=f"{settings.api_v1_prefix}/reviews",
    tags=["reviews"],
)
app.include_router(
    admin_router,
    prefix=f"{settings.api_v1_prefix}/admin",
    tags=["admin"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/db-test")
def db_test(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Database check failed",
        ) from exc
