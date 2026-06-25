from fastapi import APIRouter
from models.schemas import HealthResponse

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="ok",
        detail="Research Paper Summarizer backend is healthy."
    )
