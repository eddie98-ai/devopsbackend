from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
import logging
from .database import engine, Base
from .routers.payment_router import router as payment_router
from .config import settings

# Setup logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create database tables
Base.metadata.create_all(bind=engine)

# Security scheme for Swagger UI
security_scheme = HTTPBearer()

app = FastAPI(
    title="Payment Processing Service",
    description="A FastAPI service for processing payments with authentication via Service A",
    version="1.0.0",
    # Add security scheme to show authorize button in Swagger
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, configure this properly
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(payment_router, prefix="/payments", tags=["payments"])

@app.get("/")
def read_root():
    return {"message": "Payment Processing Service is running"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "payment-service"}

# Event handlers for startup and shutdown
@app.on_event("startup")
def startup_event():
    logger.info("Payment Processing Service starting up")

@app.on_event("shutdown")
def shutdown_event():
    logger.info("Payment Processing Service shutting down")