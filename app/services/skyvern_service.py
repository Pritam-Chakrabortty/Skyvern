"""
Skyvern API client — wraps https://api.skyvern.com/api/v1
Docs: https://docs.skyvern.com
"""
import httpx
import logging
from typing import Optional, Dict, Any
from app.config import settings
from app.models.schemas import (
    SkyvernTaskRequest,
    SkyvernTaskStatus,
    JobApplicationData,
)

logger = logging.getLogger(__name__)


class SkyvernService:
    def __init__(self):
        self.base_url = settings.SKYVERN_BASE_URL.rstrip("/")
        self.headers = {
            "x-api-key": settings.SKYVERN_API_KEY,
            "Content-Type": "application/json",
        }

    # ── Low-level HTTP ────────────────────────────────────────────────────────

    async def _post(self, path: str, body: Dict) -> Dict:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.base_url}{path}",
                json=body,
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()

    async def _get(self, path: str) -> Dict:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.base_url}{path}",
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()

    async def _upload_file(self, path: str, file_bytes: bytes,
                           filename: str, mime_type: str) -> Dict:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self.base_url}{path}",
                headers={"x-api-key": settings.SKYVERN_API_KEY},
                files={"file": (filename, file_bytes, mime_type)},
            )
            resp.raise_for_status()
            return resp.json()

    # ── Task Management ───────────────────────────────────────────────────────

    async def create_task(self, task: SkyvernTaskRequest) -> Dict:
        """Submit a new browser-automation task to Skyvern."""
        payload = {
            "url": task.url,
            "navigation_goal": task.navigation_goal,
            "navigation_payload": task.navigation_payload,
            "max_steps_override": task.max_steps_override,  # ✅
        }
        if task.data_extraction_goal:
            payload["data_extraction_goal"] = task.data_extraction_goal
        if task.webhook_callback_url:
            payload["webhook_callback_url"] = task.webhook_callback_url
        if task.error_code_mapping:
            payload["error_code_mapping"] = task.error_code_mapping

        logger.info(f"Creating Skyvern task for URL: {task.url} | max_steps: {task.max_steps_override}")
        return await self._post("/tasks", payload)

    async def get_task_status(self, task_id: str) -> SkyvernTaskStatus:
        data = await self._get(f"/tasks/{task_id}")
        return SkyvernTaskStatus(
            task_id=data.get("task_id", task_id),
            status=data.get("status", "unknown"),
            url=data.get("url"),
            output=data.get("extracted_information"),
            failure_reason=data.get("failure_reason"),
            created_at=data.get("created_at"),
            completed_at=data.get("modified_at"),
        )

    async def cancel_task(self, task_id: str) -> Dict:
        return await self._post(f"/tasks/{task_id}/cancel", {})

    async def list_tasks(self, page: int = 1, page_size: int = 20) -> Dict:
        return await self._get(f"/tasks?page={page}&page_size={page_size}")

    # ── File / Credential Upload ──────────────────────────────────────────────

    async def upload_credential_file(
        self, file_bytes: bytes, filename: str, mime_type: str
    ) -> Optional[str]:
        try:
            data = await self._upload_file(
                "/credentials/files", file_bytes, filename, mime_type
            )
            credential_id = data.get("credential_id") or data.get("id")
            logger.info(f"Uploaded credential file, id={credential_id}")
            return credential_id
        except Exception as e:
            logger.warning(f"Could not upload file to Skyvern credentials: {e}")
            return None

    # ── Navigation Goal Builder ───────────────────────────────────────────────

    def build_job_application_goal(
        self,
        app_data: JobApplicationData,
        resume_filename: str,
        resume_url: str | None = None,
        additional_doc_filenames: list[str] | None = None,
        custom_goal: str | None = None,
    ) -> str:
        if custom_goal:
            return custom_goal

        info = app_data.personal_info
        skills_str = ", ".join(app_data.skills[:10]) if app_data.skills else "as listed in resume"

        goal = f"""
Apply for the job on this page by filling out and submitting the application form.

APPLICANT DETAILS:
- Full Name: {info.first_name} {info.last_name}
- Email: {info.email}
- Phone: {info.phone}
- Address: {info.address or ""}, {info.city or ""}, {info.state or ""} {info.zip_code or ""}
- Country: {info.country or "US"}
- LinkedIn: {info.linkedin_url or ""}
- Portfolio: {info.portfolio_url or ""}
- GitHub: {info.github_url or ""}

EXPERIENCE:
- Years of experience: {app_data.years_of_experience or "as listed in resume"}
- Most recent role: {app_data.work_experience[0].title + " at " + app_data.work_experience[0].company if app_data.work_experience else "see resume"}

EDUCATION:
{chr(10).join(f"- {e.degree} in {e.field_of_study or 'N/A'}, {e.institution} ({e.graduation_year or 'N/A'})" for e in app_data.education) or "See resume"}

SKILLS: {skills_str}

WORK AUTHORIZATION: {app_data.work_authorization or "US Citizen"}
WILLING TO RELOCATE: {"Yes" if app_data.willing_to_relocate else "No"}
DESIRED SALARY: {app_data.desired_salary or "Negotiable"}
AVAILABLE START DATE: {app_data.available_start_date or "Immediately"}

RESUME:
- Filename: {resume_filename}
- Public Download URL: {resume_url or "not available"}

{"ADDITIONAL DOCUMENTS: " + ", ".join(additional_doc_filenames) if additional_doc_filenames else ""}

CUSTOM ANSWERS FOR SPECIFIC QUESTIONS:
{chr(10).join(f'- "{q}": {a}' for q, a in app_data.custom_answers.items()) if app_data.custom_answers else "Use judgment based on the applicant profile above."}

INSTRUCTIONS:
1. Fill every required field using the applicant details above.
2. When a resume/file upload field appears, download the resume from this URL and upload it: {resume_url or resume_filename}
3. For questions not covered above, use the best answer based on the profile.
4. Do NOT submit if any required field cannot be completed.
5. Click the final submit button after all fields are filled.
6. Confirm submission was successful before finishing.
7. This form may have multiple pages/sections — continue through ALL of them until final submission.
8. Do not stop until the form is fully submitted and a confirmation page is shown.
""".strip()

        return goal

    def build_navigation_payload(
        self,
        app_data: JobApplicationData,
        resume_url: str | None = None,
    ) -> Dict[str, Any]:
        info = app_data.personal_info
        payload: Dict[str, Any] = {
            "first_name": info.first_name,
            "last_name": info.last_name,
            "full_name": f"{info.first_name} {info.last_name}",
            "email": info.email,
            "phone": info.phone,
            "address": info.address,
            "city": info.city,
            "state": info.state,
            "zip": info.zip_code,
            "country": info.country,
            "linkedin_url": info.linkedin_url,
            "portfolio_url": info.portfolio_url,
            "github_url": info.github_url,
            "years_of_experience": app_data.years_of_experience,
            "desired_salary": app_data.desired_salary,
            "work_authorization": app_data.work_authorization,
            "willing_to_relocate": app_data.willing_to_relocate,
            "available_start_date": app_data.available_start_date,
            "skills": app_data.skills,
            "resume_url": resume_url,
            "resume_file_url": resume_url,
        }
        payload.update(app_data.custom_answers)
        payload.update(app_data.extra_fields)
        return {k: v for k, v in payload.items() if v is not None}


skyvern_service = SkyvernService()