"""
FastAPI main application for NYC Misalignment MVP.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine
from app.models import Base
from app.routes import projects, scores, transit

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="NYC Misalignment API",
    description="API for detecting misalignment between capital spending/schedules and observable results for NYC public projects",
    version="0.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(projects.router, prefix="/api/v1", tags=["projects"])
app.include_router(scores.router, prefix="/api/v1", tags=["scores"])
app.include_router(transit.router, prefix="/api/v1", tags=["transit"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "NYC Misalignment API",
        "version": "0.1.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}

