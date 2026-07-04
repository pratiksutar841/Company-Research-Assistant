import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Load local environment variables from .env if present
load_dotenv()

from app.routers import research, settings
from app.logging.logger import logger

# Initialize FastAPI with production metadata
app = FastAPI(
    title="AI Company Research Assistant API",
    description="Backend service for company research profiling, crawling, AI analysis, and PDF compilation.",
    version="1.0.0"
)

# Enable CORS for frontend client interactions (allows all origins for hackathon portability)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include sub-routers under api prefix
app.include_router(research.router, prefix="/api")
app.include_router(settings.router, prefix="/api")

@app.get("/")
def read_root():
    return {
        "status": "healthy",
        "service": "AI Company Research Assistant Backend",
        "version": "1.0.0"
    }

# Global exception handler for safety and logging
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global unhandled exception on {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please check logs."}
    )

if __name__ == "__main__":
    import uvicorn
    # Read host and port from config or default to 8000
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    logger.info(f"Starting server on {host}:{port}")
    uvicorn.run("main:app", host=host, port=port, reload=True)
