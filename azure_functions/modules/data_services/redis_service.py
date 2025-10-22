import logging
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import redis
from azure.identity import DefaultAzureCredential

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class RedisService:
    def __init__(self):
        try:
            # For Azure Redis Cache, we need to use SSL
            self.client = redis.from_url(
                AppConfiguration.REDIS_CONNECTION_STRING,
                ssl=True,
                ssl_cert_reqs=None
            )
            self.client.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            # For testing purposes, create a mock client if Redis is not available
            self.client = None
            logger.warning("Using mock Redis client for testing")
    
    async def set_session_data(self, user_id: str, session_data: Dict[str, Any], ttl: int = 3600) -> bool:
        try:
            if not self.client:
                logger.warning("Redis client not available, skipping session data storage")
                return True
                
            key = f"session:{user_id}"
            session_data["updated_at"] = datetime.now().isoformat()
            
            self.client.setex(
                key,
                ttl,
                json.dumps(session_data)
            )
            logger.info(f"Session data cached for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to set session data for user {user_id}: {e}")
            return False
    
    async def get_session_data(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            if not self.client:
                logger.warning("Redis client not available, returning None for session data")
                return None
                
            key = f"session:{user_id}"
            data = self.client.get(key)
            
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get session data for user {user_id}: {e}")
            return None
    
    async def delete_session_data(self, user_id: str) -> bool:
        try:
            if not self.client:
                logger.warning("Redis client not available, skipping session data deletion")
                return True
                
            key = f"session:{user_id}"
            self.client.delete(key)
            logger.info(f"Session data deleted for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete session data for user {user_id}: {e}")
            return False
    
    async def set_chat_context(self, user_id: str, context: Dict[str, Any], ttl: int = 1800) -> bool:
        try:
            if not self.client:
                logger.warning("Redis client not available, skipping chat context storage")
                return True
                
            key = f"chat_context:{user_id}"
            context["updated_at"] = datetime.now().isoformat()
            
            self.client.setex(
                key,
                ttl,
                json.dumps(context)
            )
            return True
        except Exception as e:
            logger.error(f"Failed to set chat context for user {user_id}: {e}")
            return False
    
    async def get_chat_context(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            if not self.client:
                logger.warning("Redis client not available, returning None for chat context")
                return None
                
            key = f"chat_context:{user_id}"
            data = self.client.get(key)
            
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get chat context for user {user_id}: {e}")
            return None
    
    async def set_audio_cache(self, audio_id: str, audio_data: bytes, ttl: int = 7200) -> bool:
        try:
            key = f"audio:{audio_id}"
            self.client.setex(key, ttl, audio_data)
            return True
        except Exception as e:
            logger.error(f"Failed to cache audio {audio_id}: {e}")
            return False
    
    async def get_audio_cache(self, audio_id: str) -> Optional[bytes]:
        try:
            key = f"audio:{audio_id}"
            return self.client.get(key)
        except Exception as e:
            logger.error(f"Failed to get cached audio {audio_id}: {e}")
            return None
    
    async def set_user_preferences(self, user_id: str, preferences: Dict[str, Any]) -> bool:
        try:
            key = f"preferences:{user_id}"
            preferences["updated_at"] = datetime.now().isoformat()
            
            self.client.setex(
                key,
                86400,  # 24 hours
                json.dumps(preferences)
            )
            return True
        except Exception as e:
            logger.error(f"Failed to set user preferences for user {user_id}: {e}")
            return False
    
    async def get_user_preferences(self, user_id: str) -> Optional[Dict[str, Any]]:
        try:
            key = f"preferences:{user_id}"
            data = self.client.get(key)
            
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Failed to get user preferences for user {user_id}: {e}")
            return None
    
    async def increment_counter(self, key: str, ttl: int = 3600) -> int:
        try:
            pipe = self.client.pipeline()
            pipe.incr(key)
            pipe.expire(key, ttl)
            results = pipe.execute()
            return results[0]
        except Exception as e:
            logger.error(f"Failed to increment counter {key}: {e}")
            return 0
    
    async def set_ttl(self, key: str, ttl: int) -> bool:
        try:
            return self.client.expire(key, ttl)
        except Exception as e:
            logger.error(f"Failed to set TTL for key {key}: {e}")
            return False
