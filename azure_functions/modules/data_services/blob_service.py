import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
from azure.storage.blob import BlobServiceClient, BlobClient
from azure.core.exceptions import ResourceNotFoundError

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class BlobService:
    def __init__(self):
        try:
            # Check if we have valid configuration
            if (not hasattr(AppConfiguration, 'BLOB_STORAGE_CONNECTION_STRING') or 
                not AppConfiguration.BLOB_STORAGE_CONNECTION_STRING or
                AppConfiguration.BLOB_STORAGE_CONNECTION_STRING == "your_connection_string"):
                logger.warning("Blob Storage configuration is missing or invalid. Service will be disabled.")
                self.blob_service_client = None
                self.container_name = None
                return
            
            self.blob_service_client = BlobServiceClient.from_connection_string(
                AppConfiguration.BLOB_STORAGE_CONNECTION_STRING
            )
            self.container_name = AppConfiguration.BLOB_CONTAINER_NAME
        except Exception as e:
            logger.error(f"Failed to initialize Blob Storage: {e}")
            self.blob_service_client = None
            self.container_name = None
        self._initialize_container()
    
    def _initialize_container(self):
        try:
            # Check if container exists first
            try:
                self.blob_service_client.get_container_client(self.container_name).get_container_properties()
                logger.info(f"Blob container {self.container_name} already exists")
            except ResourceNotFoundError:
                # Container doesn't exist, create it
                self.blob_service_client.create_container(
                    name=self.container_name
                )
                logger.info(f"Blob container {self.container_name} created")
        except Exception as e:
            logger.error(f"Failed to initialize blob container: {e}")
    
    async def upload_audio(self, user_id: str, audio_data: bytes, content_type: str = "audio/mpeg") -> Optional[str]:
        try:
            audio_id = str(uuid.uuid4())
            blob_name = f"audio/{user_id}/{audio_id}.mp3"
            
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            blob_client.upload_blob(
                audio_data,
                content_type=content_type,
                overwrite=True
            )
            
            logger.info(f"Audio uploaded: {blob_name}")
            return blob_name
        except Exception as e:
            logger.error(f"Failed to upload audio for user {user_id}: {e}")
            return None
    
    async def download_audio(self, blob_name: str) -> Optional[bytes]:
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            audio_data = blob_client.download_blob().readall()
            return audio_data
        except ResourceNotFoundError:
            logger.warning(f"Audio blob not found: {blob_name}")
            return None
        except Exception as e:
            logger.error(f"Failed to download audio {blob_name}: {e}")
            return None
    
    async def delete_audio(self, blob_name: str) -> bool:
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            blob_client.delete_blob()
            logger.info(f"Audio deleted: {blob_name}")
            return True
        except ResourceNotFoundError:
            logger.warning(f"Audio blob not found for deletion: {blob_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete audio {blob_name}: {e}")
            return False
    
    async def upload_attachment(self, user_id: str, file_data: bytes, filename: str, content_type: str) -> Optional[str]:
        try:
            attachment_id = str(uuid.uuid4())
            blob_name = f"attachments/{user_id}/{attachment_id}_{filename}"
            
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            blob_client.upload_blob(
                file_data,
                content_type=content_type,
                overwrite=True
            )
            
            logger.info(f"Attachment uploaded: {blob_name}")
            return blob_name
        except Exception as e:
            logger.error(f"Failed to upload attachment for user {user_id}: {e}")
            return None
    
    async def get_audio_url(self, blob_name: str, expiry_hours: int = 1) -> Optional[str]:
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            from datetime import timedelta
            expiry_time = datetime.utcnow() + timedelta(hours=expiry_hours)
            
            url = blob_client.generate_sas_url(
                permission="read",
                expiry=expiry_time
            )
            
            return url
        except Exception as e:
            logger.error(f"Failed to generate audio URL for {blob_name}: {e}")
            return None
    
    async def list_user_audio(self, user_id: str) -> List[Dict[str, Any]]:
        try:
            container_client = self.blob_service_client.get_container_client(
                container=self.container_name
            )
            
            blobs = container_client.list_blobs(name_starts_with=f"audio/{user_id}/")
            
            audio_files = []
            for blob in blobs:
                audio_files.append({
                    "name": blob.name,
                    "size": blob.size,
                    "last_modified": blob.last_modified.isoformat(),
                    "content_type": blob.content_settings.content_type
                })
            
            return audio_files
        except Exception as e:
            logger.error(f"Failed to list audio files for user {user_id}: {e}")
            return []
    
    async def cleanup_old_audio(self, user_id: str, days_old: int = 7) -> int:
        try:
            from datetime import timedelta
            cutoff_date = datetime.utcnow() - timedelta(days=days_old)
            
            container_client = self.blob_service_client.get_container_client(
                container=self.container_name
            )
            
            blobs = container_client.list_blobs(name_starts_with=f"audio/{user_id}/")
            
            deleted_count = 0
            for blob in blobs:
                if blob.last_modified.replace(tzinfo=None) < cutoff_date:
                    blob_client = container_client.get_blob_client(blob.name)
                    blob_client.delete_blob()
                    deleted_count += 1
            
            logger.info(f"Cleaned up {deleted_count} old audio files for user {user_id}")
            return deleted_count
        except Exception as e:
            logger.error(f"Failed to cleanup old audio for user {user_id}: {e}")
            return 0
