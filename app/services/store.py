from typing import Dict, Optional
from app.models.schemas import ApplicationResponse, FileUploadResponse

_applications: Dict[str, ApplicationResponse] = {}
_files: Dict[str, FileUploadResponse] = {}

class ApplicationStore:
    def save(self, app: ApplicationResponse):
        _applications[app.application_id] = app

    def get(self, application_id: str) -> Optional[ApplicationResponse]:
        return _applications.get(application_id)

    def list_all(self):
        return list(_applications.values())

    def update_status(self, application_id: str, **kwargs):
        app = _applications.get(application_id)
        if app:
            updated = app.model_copy(update=kwargs)
            _applications[application_id] = updated
            return updated
        return None

class FileStore:
    def save(self, file_meta: FileUploadResponse):
        _files[file_meta.file_id] = file_meta

    def get(self, file_id: str) -> Optional[FileUploadResponse]:
        return _files.get(file_id)

    def list_all(self):
        return list(_files.values())

application_store = ApplicationStore()
file_store = FileStore()