"""
Supabase Storage Service
Uploads files to Supabase and returns public URLs for Skyvern to download.
"""
import logging
from supabase import create_client, Client
from app.config import settings

logger = logging.getLogger(__name__)


class SupabaseService:
    def __init__(self):
        self.client: Client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_KEY
        )
        self.bucket = settings.SUPABASE_BUCKET

    def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        mime_type: str,
        folder: str = "resumes"
    ) -> str:
        """
        Upload file to Supabase Storage.
        Returns the public URL.
        """
        path = f"{folder}/{filename}"

        try:
            # Upload to Supabase bucket
            self.client.storage.from_(self.bucket).upload(
                path=path,
                file=file_bytes,
                file_options={"content-type": mime_type, "upsert": "true"}
            )

            # Get public URL
            public_url = self.client.storage.from_(self.bucket).get_public_url(path)
            logger.info(f"✅ Uploaded to Supabase: {public_url}")
            return public_url

        except Exception as e:
            logger.error(f"❌ Supabase upload failed: {e}")
            raise

    def delete_file(self, filename: str, folder: str = "resumes"):
        """Delete a file from Supabase Storage."""
        try:
            path = f"{folder}/{filename}"
            self.client.storage.from_(self.bucket).remove([path])
            logger.info(f"🗑️ Deleted from Supabase: {path}")
        except Exception as e:
            logger.warning(f"Could not delete file from Supabase: {e}")

    def get_public_url(self, filename: str, folder: str = "resumes") -> str:
        """Get public URL for an existing file."""
        path = f"{folder}/{filename}"
        return self.client.storage.from_(self.bucket).get_public_url(path)


supabase_service = SupabaseService()