from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.config import get_settings
from app.database import Base, engine, get_db
from routes.auth_routes import router as auth_router
from routes.repository_routes import router as repository_router
from routes.github_routes import router as github_router
from routes.analysis_routes import router as analysis_router
from routes.report_routes import router as report_router

settings = get_settings()
app = FastAPI(title=settings.app_name)
app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(repository_router, prefix="/repositories", tags=["repositories"])
app.include_router(github_router, prefix="/github", tags=["github"])
app.include_router(analysis_router, prefix="/analysis", tags=["analysis"])
app.include_router(report_router, prefix="/reports", tags=["reports"])


@app.on_event("startup")
def startup_event():
    try:
        Base.metadata.create_all(engine)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as exc:
        raise RuntimeError(
            "Database connectivity failed. Check DATABASE_URL and database availability."
        ) from exc


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/db-test")
def db_test(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
