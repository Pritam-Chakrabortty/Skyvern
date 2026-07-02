from pydantic import BaseModel, HttpUrl, Field, field_validator
from typing import Optional, Dict, Any, List
from enum import Enum
from datetime import datetime


# ── Enums ─────────────────────────────────────────────────────────────────────

class ApplicationStatus(str, Enum):
    PENDING   = "pending"
    QUEUED    = "queued"
    RUNNING   = "running"
    COMPLETED = "completed"
    FAILED    = "failed"
    CANCELLED = "cancelled"


class DocumentType(str, Enum):
    RESUME         = "resume"
    COVER_LETTER   = "cover_letter"
    TRANSCRIPT     = "transcript"
    CERTIFICATE    = "certificate"
    OTHER          = "other"


# ── Job Application JSON Schema ───────────────────────────────────────────────

class PersonalInfo(BaseModel):
    first_name: str
    last_name: str
    email: str
    phone: str
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = "US"
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    github_url: Optional[str] = None


class WorkExperience(BaseModel):
    company: str
    title: str
    start_date: str
    end_date: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None


class Education(BaseModel):
    institution: str
    degree: str
    field_of_study: Optional[str] = None
    graduation_year: Optional[int] = None
    gpa: Optional[float] = None


class JobApplicationData(BaseModel):
    """
    The JSON a user uploads describing their profile & target job.
    """
    personal_info: PersonalInfo
    work_experience: List[WorkExperience] = []
    education: List[Education] = []
    skills: List[str] = []
    years_of_experience: Optional[int] = None
    desired_salary: Optional[str] = None
    available_start_date: Optional[str] = None
    willing_to_relocate: Optional[bool] = False
    work_authorization: Optional[str] = "US Citizen"
    custom_answers: Dict[str, str] = Field(
        default_factory=dict,
        description="Free-form Q&A for custom application questions"
    )
    extra_fields: Dict[str, Any] = Field(
        default_factory=dict,
        description="Any additional form fields to fill, keyed by label"
    )

    @field_validator("work_experience")
    @classmethod
    def sort_experience(cls, v):
        return sorted(v, key=lambda x: x.start_date, reverse=True)


# ── Upload Responses ──────────────────────────────────────────────────────────

class FileUploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: DocumentType
    file_path: str
    size_bytes: int
    uploaded_at: datetime
    skyvern_credential_id: Optional[str] = None


# ── Application Requests / Responses ─────────────────────────────────────────

class CreateApplicationRequest(BaseModel):
    job_url: HttpUrl = Field(..., description="URL of the job application page")
    resume_file_id: str = Field(..., description="File ID returned from /uploads/resume")
    application_data: JobApplicationData
    additional_document_ids: List[str] = Field(
        default_factory=list,
        description="Optional extra document file IDs (cover letter, etc.)"
    )
    navigation_goal: Optional[str] = Field(
        default=None,
        description="Override the default Skyvern navigation goal prompt"
    )
    webhook_url: Optional[str] = Field(
        default=None,
        description="URL Skyvern will POST results to when task finishes"
    )
    max_steps: int = Field(
        default=50,                                  # ✅ increased from 10
        description="Maximum steps Skyvern can take to complete the application"
    )


class ApplicationResponse(BaseModel):
    application_id: str
    skyvern_task_id: Optional[str] = None
    job_url: str
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime
    resume_file_id: str
    error_message: Optional[str] = None
    result_url: Optional[str] = None
    screenshot_url: Optional[str] = None
    steps_completed: Optional[int] = None


class ApplicationListResponse(BaseModel):
    total: int
    applications: List[ApplicationResponse]


# ── Skyvern Task Structures ───────────────────────────────────────────────────

class SkyvernTaskRequest(BaseModel):
    url: str
    navigation_goal: str
    data_extraction_goal: Optional[str] = None
    navigation_payload: Dict[str, Any] = Field(default_factory=dict)
    webhook_callback_url: Optional[str] = None
    totp_verification_url: Optional[str] = None
    error_code_mapping: Optional[Dict[str, str]] = None
    max_steps_override: int = 50                     # ✅ increased from default 10


class SkyvernTaskStatus(BaseModel):
    task_id: str
    status: str
    url: Optional[str] = None
    output: Optional[Dict[str, Any]] = None
    failure_reason: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None


# ── Agent Discovery ───────────────────────────────────────────────────────────

class AgentTemplate(BaseModel):
    id: str
    name: str
    description: str
    category: str
    skyvern_workflow_id: Optional[str] = None


class AgentListResponse(BaseModel):
    agents: List[AgentTemplate]