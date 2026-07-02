"""
/api/v1/applications
Create, track, and manage automated job applications via Skyvern.
"""
import uuid
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from typing import Optional

from app.models.schemas import (
    CreateApplicationRequest,
    ApplicationResponse,
    ApplicationListResponse,
    ApplicationStatus,
    SkyvernTaskRequest,
)
from app.services.store import application_store, file_store
from app.services.skyvern_service import skyvern_service
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


async def _run_skyvern_task(application_id: str):
    app_record = application_store.get(application_id)
    if not app_record:
        return
    try:
        application_store.update_status(
            application_id,
            status=ApplicationStatus.RUNNING,
            updated_at=datetime.now(timezone.utc)
        )
        logger.info(f"Skyvern task dispatched for application {application_id}")
    except Exception as e:
        logger.error(f"Background task error for {application_id}: {e}")
        application_store.update_status(
            application_id,
            status=ApplicationStatus.FAILED,
            error_message=str(e),
            updated_at=datetime.now(timezone.utc),
        )


@router.post(
    "/",
    response_model=ApplicationResponse,
    status_code=202,
    summary="Submit a job application",
    description="""
Upload a job URL + your profile JSON and let Skyvern fill and submit the form.

**Flow:**
1. Upload your resume via `POST /api/v1/uploads/resume`
2. (Optional) upload supporting docs via `POST /api/v1/uploads/document`
3. Call this endpoint with the job URL, your resume file_id, and the application JSON
4. Poll `GET /api/v1/applications/{id}` or wait for the webhook
""",
)
async def create_application(
    request: CreateApplicationRequest,
    background_tasks: BackgroundTasks,
):
    # Validate resume exists
    resume_meta = file_store.get(request.resume_file_id)
    if not resume_meta:
        raise HTTPException(
            status_code=404,
            detail=f"Resume file_id '{request.resume_file_id}' not found. Upload it first via /api/v1/uploads/resume",
        )

    # ✅ Get Supabase public URL
    resume_filename = resume_meta.filename
    resume_url = resume_meta.file_path  # This is now the Supabase public URL
    logger.info(f"Resume public URL: {resume_url}")

    # Validate any extra documents
    additional_doc_filenames = []
    for doc_id in request.additional_document_ids:
        doc_meta = file_store.get(doc_id)
        if not doc_meta:
            raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")
        additional_doc_filenames.append(doc_meta.filename)

    # ✅ Build Skyvern task with resume URL
    goal = skyvern_service.build_job_application_goal(
        app_data=request.application_data,
        resume_filename=resume_filename,
        resume_url=resume_url,
        additional_doc_filenames=additional_doc_filenames or None,
        custom_goal=request.navigation_goal,
    )

    # ✅ Build payload with resume URL
    payload = skyvern_service.build_navigation_payload(
        request.application_data,
        resume_url=resume_url,
    )

    # If resume was uploaded to Skyvern credentials, add credential id
    if resume_meta.skyvern_credential_id:
        payload["__resume_credential_id"] = resume_meta.skyvern_credential_id

    skyvern_task_id: Optional[str] = None
    status = ApplicationStatus.QUEUED
    error_message = None

    if not settings.SKYVERN_API_KEY:
        logger.warning("SKYVERN_API_KEY not set — skipping real task submission")
        status = ApplicationStatus.PENDING
        error_message = "SKYVERN_API_KEY not configured. Set it in .env to enable real automation."
    else:
        try:
            task_request = SkyvernTaskRequest(
                url=str(request.job_url),
                navigation_goal=goal,
                navigation_payload=payload,
                webhook_callback_url=request.webhook_url,
            )
            result = await skyvern_service.create_task(task_request)
            skyvern_task_id = result.get("task_id") or result.get("id")
            logger.info(f"Skyvern task created: {skyvern_task_id}")
        except Exception as e:
            logger.error(f"Failed to create Skyvern task: {e}")
            status = ApplicationStatus.FAILED
            error_message = str(e)

    now = datetime.now(timezone.utc)
    app_record = ApplicationResponse(
        application_id=str(uuid.uuid4()),
        skyvern_task_id=skyvern_task_id,
        job_url=str(request.job_url),
        status=status,
        created_at=now,
        updated_at=now,
        resume_file_id=request.resume_file_id,
        error_message=error_message,
    )
    application_store.save(app_record)

    if skyvern_task_id:
        background_tasks.add_task(_run_skyvern_task, app_record.application_id)

    return app_record


@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Get application status",
)
async def get_application(application_id: str):
    record = application_store.get(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Application not found")

    if record.skyvern_task_id and settings.SKYVERN_API_KEY:
        try:
            task_status = await skyvern_service.get_task_status(record.skyvern_task_id)
            status_map = {
                "created":    ApplicationStatus.QUEUED,
                "queued":     ApplicationStatus.QUEUED,
                "running":    ApplicationStatus.RUNNING,
                "completed":  ApplicationStatus.COMPLETED,
                "failed":     ApplicationStatus.FAILED,
                "cancelled":  ApplicationStatus.CANCELLED,
                "terminated": ApplicationStatus.FAILED,
            }
            new_status = status_map.get(task_status.status.lower(), ApplicationStatus.RUNNING)
            record = application_store.update_status(
                application_id,
                status=new_status,
                error_message=task_status.failure_reason,
                updated_at=datetime.now(timezone.utc),
            )
        except Exception as e:
            logger.warning(f"Could not refresh Skyvern status: {e}")

    return record


@router.get(
    "/",
    response_model=ApplicationListResponse,
    summary="List all applications",
)
async def list_applications(
    status: Optional[ApplicationStatus] = Query(default=None, description="Filter by status"),
):
    all_apps = application_store.list_all()
    if status:
        all_apps = [a for a in all_apps if a.status == status]
    return ApplicationListResponse(total=len(all_apps), applications=all_apps)


@router.post(
    "/{application_id}/cancel",
    response_model=ApplicationResponse,
    summary="Cancel a running application",
)
async def cancel_application(application_id: str):
    record = application_store.get(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Application not found")

    if record.status not in (ApplicationStatus.QUEUED, ApplicationStatus.RUNNING):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot cancel application in status '{record.status}'",
        )

    if record.skyvern_task_id and settings.SKYVERN_API_KEY:
        try:
            await skyvern_service.cancel_task(record.skyvern_task_id)
        except Exception as e:
            logger.warning(f"Skyvern cancel failed: {e}")

    return application_store.update_status(
        application_id,
        status=ApplicationStatus.CANCELLED,
        updated_at=datetime.now(timezone.utc),
    )


@router.post(
    "/webhook/skyvern",
    summary="Webhook receiver for Skyvern task completion callbacks",
    include_in_schema=True,
)
async def skyvern_webhook(payload: dict):
    task_id = payload.get("task_id")
    status  = payload.get("status", "").lower()
    logger.info(f"Webhook received: task_id={task_id}, status={status}")

    if not task_id:
        return {"ok": True}

    for app in application_store.list_all():
        if app.skyvern_task_id == task_id:
            status_map = {
                "completed":  ApplicationStatus.COMPLETED,
                "failed":     ApplicationStatus.FAILED,
                "cancelled":  ApplicationStatus.CANCELLED,
                "terminated": ApplicationStatus.FAILED,
            }
            new_status = status_map.get(status, ApplicationStatus.RUNNING)
            application_store.update_status(
                app.application_id,
                status=new_status,
                error_message=payload.get("failure_reason"),
                result_url=payload.get("url"),
                screenshot_url=payload.get("screenshot_url"),
                steps_completed=payload.get("steps_completed"),
                updated_at=datetime.now(timezone.utc),
            )
            break

    return {"ok": True}