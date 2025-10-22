import logging
from typing import Optional, Dict, Any
from datetime import datetime

from .user_model import User, ChatMessage

logger = logging.getLogger(__name__)


class UserService:
    
    def __init__(self, firebase_service=None):
        self.firebase_service = firebase_service
    
    async def create_user(self, user_data: Dict[str, Any]) -> str:
        try:
            if self.firebase_service:
                return await self.firebase_service.create_user(user_data)
            else:
                user = User.from_firebase_dict(user_data)
                logger.info(f"User created: {user.id}")
                return user.id
        except Exception as e:
            logger.error(f"Failed to create user: {e}")
            raise
    
    async def get_user(self, user_id: str) -> Optional[User]:
        try:
            if self.firebase_service:
                return await self.firebase_service.get_user(user_id)
            else:
                return User(id=user_id, name="Test User", email="test@example.com")
        except Exception as e:
            logger.error(f"Failed to get user {user_id}: {e}")
            return None
    
    async def update_user(self, user_id: str, user_data: Dict[str, Any]) -> bool:
        try:
            if self.firebase_service:
                return await self.firebase_service.update_user(user_id, user_data)
            else:
                logger.info(f"User {user_id} updated")
                return True
        except Exception as e:
            logger.error(f"Failed to update user {user_id}: {e}")
            return False
    
    async def delete_user(self, user_id: str) -> bool:
        try:
            if self.firebase_service:
                return await self.firebase_service.delete_user(user_id)
            else:
                logger.info(f"User {user_id} deleted")
                return True
        except Exception as e:
            logger.error(f"Failed to delete user {user_id}: {e}")
            return False
    
    async def save_chat_message(self, user_id: str, message: ChatMessage) -> bool:
        try:
            if self.firebase_service:
                return await self.firebase_service.save_chat_message(user_id, message)
            else:
                logger.info(f"Chat message saved for user {user_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to save chat message for user {user_id}: {e}")
            return False
    
    async def load_chat_history(self, user_id: str, limit: int = 50) -> list[ChatMessage]:
        try:
            if self.firebase_service:
                return await self.firebase_service.load_chat_history(user_id, limit)
            else:
                return []
        except Exception as e:
            logger.error(f"Failed to load chat history for user {user_id}: {e}")
            return []
    
    async def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        try:
            if self.firebase_service:
                return await self.firebase_service.verify_token(token)
            else:
                return {"uid": "test-user", "email": "test@example.com"}
        except Exception as e:
            logger.error(f"Failed to verify token: {e}")
            return None
    
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        try:
            if self.firebase_service:
                return await self.firebase_service.get_user_by_email(email)
            else:
                return {"uid": "test-user", "email": email}
        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            return None
