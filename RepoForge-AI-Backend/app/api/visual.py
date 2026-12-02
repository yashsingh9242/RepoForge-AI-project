"""HTTP routes consumed by the React frontend (Visual Task Factory)."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app import config
from app.visual.service import ServiceError, VisualService
from app.visual.store import Store

router = APIRouter(prefix="/api", tags=["Visual Task Factory"])


@lru_cache(maxsize=1)
def get_service() -> VisualService:
    return VisualService(Store(config.DATABASE_PATH))


def base_url(request: Request) -> str:
    return config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")


def run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ServiceError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc


class ImageGenerateRequest(BaseModel):
    category: str = Field(min_length=1, max_length=60)
    prompt: str = Field(min_length=3, max_length=500)
    quantity: int = Field(default=1, ge=1, le=12)


class TaskGenerateRequest(BaseModel):
    datasetId: Optional[str] = Field(default=None, max_length=100)
    imageIds: Optional[list[str]] = Field(default=None, max_length=100)
    taskTypes: Optional[list[str]] = Field(default=None, max_length=10)


class EvaluationRequest(BaseModel):
    model: str = Field(min_length=1, max_length=80)
    datasetId: str = Field(min_length=1, max_length=100)


@router.get("/dashboard")
def dashboard(svc: VisualService = Depends(get_service)):
    return run(svc.dashboard)


@router.get("/images")
def list_images(request: Request, svc: VisualService = Depends(get_service)):
    return run(svc.list_images, base_url(request))


@router.post("/images/generate")
def generate_images(data: ImageGenerateRequest, request: Request, svc: VisualService = Depends(get_service)):
    return run(svc.generate_images, data.category, data.prompt, data.quantity, base_url(request))


@router.get("/datasets")
def list_datasets(svc: VisualService = Depends(get_service)):
    return run(svc.list_datasets)


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, request: Request, svc: VisualService = Depends(get_service)):
    return run(svc.get_dataset, dataset_id, base_url(request))


@router.get("/tasks")
def list_tasks(datasetId: Optional[str] = None, imageId: Optional[str] = None, svc: VisualService = Depends(get_service)):
    return run(svc.list_tasks, datasetId, imageId)


@router.post("/tasks/generate")
def generate_tasks(data: TaskGenerateRequest, svc: VisualService = Depends(get_service)):
    return run(svc.generate_tasks, data.datasetId, data.imageIds, data.taskTypes)


@router.get("/tasks/{task_id}")
def get_task(task_id: str, svc: VisualService = Depends(get_service)):
    return run(svc.get_task, task_id)


@router.get("/evaluations")
def list_evaluations(svc: VisualService = Depends(get_service)):
    return run(svc.list_evaluations)


@router.post("/evaluations")
def create_evaluation(data: EvaluationRequest, svc: VisualService = Depends(get_service)):
    return run(svc.create_evaluation, data.model, data.datasetId)


@router.get("/evaluations/{evaluation_id}")
def get_evaluation(evaluation_id: str, svc: VisualService = Depends(get_service)):
    return run(svc.get_evaluation, evaluation_id)


@router.get("/results")
def results(svc: VisualService = Depends(get_service)):
    return run(svc.results)


@router.get("/reports")
def reports(svc: VisualService = Depends(get_service)):
    return run(svc.reports)


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, svc: VisualService = Depends(get_service)):
    content, filename = run(svc.report_csv, report_id)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Access-Control-Expose-Headers": "Content-Disposition"},
    )
