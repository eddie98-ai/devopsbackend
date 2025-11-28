from fastapi import FastAPI
from fastapi.security import HTTPBearer
from .database import engine, Base
from .routers.auth_router import router as auth_router
from .config import settings
import logging

# Setup logging
logging.basicConfig(level=settings.log_level_int)
logger = logging.getLogger(__name__)

# Create database tables
Base.metadata.create_all(bind=engine)

# Security scheme for Bearer token
bearer_scheme = HTTPBearer()

app = FastAPI(
    title="Authentication Service",
    description="A FastAPI authentication service with JWT, PostgreSQL, and Redis caching",
    version="1.0.0",
    # Define the security scheme for OpenAPI documentation
)

# Include routers
app.include_router(auth_router, prefix="/auth", tags=["auth"])

@app.get("/")
def read_root():
    return {"message": "Authentication Service is running"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "auth-service"}

# Event handlers for startup and shutdown
@app.on_event("startup")
async def startup_event():
    logger.info("Authentication Service starting up")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Authentication Service shutting down")