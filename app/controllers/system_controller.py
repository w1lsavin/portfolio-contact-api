"""Operational endpoints: health check and usage metrics."""

from fastapi import APIRouter, Depends

from app.dependencies import get_metrics_service
from app.schemas.common import HealthResponse, MetricsResponse
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Health check")
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/metrics", response_model=MetricsResponse, summary="Usage statistics")
def get_metrics(metrics_service: MetricsService = Depends(get_metrics_service)) -> MetricsResponse:
    return metrics_service.snapshot()
