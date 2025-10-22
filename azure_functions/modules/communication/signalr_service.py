import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

# Azure Communication Identity - will be imported inside class to handle compatibility issues
COMMUNICATION_IDENTITY_AVAILABLE = False

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class SignalRService:
    def __init__(self):
        # Try to import Azure Communication Identity inside the class
        try:
            from azure.communication.identity import CommunicationIdentityClient
            from azure.communication.identity.models import CommunicationTokenScope
            from azure.communication.identity.models import CommunicationUserIdentifier
            
            self.connection_string = AppConfiguration.SIGNALR_CONNECTION_STRING
            self.identity_client = CommunicationIdentityClient.from_connection_string(
                self.connection_string
            )
            self.CommunicationTokenScope = CommunicationTokenScope
            self.CommunicationUserIdentifier = CommunicationUserIdentifier
            logger.info("SignalR service initialized successfully")
        except Exception as e:
            logger.warning(f"SignalR service disabled - Azure Communication Identity not available: {e}")
            self.identity_client = None
            self.CommunicationTokenScope = None
            self.CommunicationUserIdentifier = None
    
    async def create_user_token(self, user_id: str) -> Optional[str]:
        if not self.identity_client:
            logger.warning("SignalR service not available - cannot create user token")
            return None
            
        try:
            user = self.CommunicationUserIdentifier(user_id)
            
            token_response = self.identity_client.issue_token(
                user=user,
                scopes=[self.CommunicationTokenScope.CHAT]
            )
            
            logger.info(f"SignalR token created for user {user_id}")
            return token_response.token
        except Exception as e:
            logger.error(f"Failed to create SignalR token for user {user_id}: {e}")
            return None
    
    async def send_message_to_user(self, user_id: str, message: Dict[str, Any]) -> bool:
        try:
            # This would typically use SignalR Hub to send real-time messages
            # For now, we'll simulate the functionality
            logger.info(f"Message sent to user {user_id}: {message.get('type', 'unknown')}")
            return True
        except Exception as e:
            logger.error(f"Failed to send message to user {user_id}: {e}")
            return False
    
    async def send_audio_message(self, user_id: str, audio_url: str, text: str) -> bool:
        try:
            message = {
                "type": "audio_message",
                "audio_url": audio_url,
                "text": text,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send audio message to user {user_id}: {e}")
            return False
    
    async def send_text_message(self, user_id: str, text: str) -> bool:
        try:
            message = {
                "type": "text_message",
                "text": text,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send text message to user {user_id}: {e}")
            return False
    
    async def send_notification(self, user_id: str, notification: Dict[str, Any]) -> bool:
        try:
            message = {
                "type": "notification",
                "notification": notification,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send notification to user {user_id}: {e}")
            return False
    
    async def send_reminder_notification(self, user_id: str, reminder: Dict[str, Any]) -> bool:
        try:
            message = {
                "type": "reminder",
                "reminder": reminder,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send reminder notification to user {user_id}: {e}")
            return False
    
    async def send_engagement_message(self, user_id: str, greeting: str) -> bool:
        try:
            message = {
                "type": "engagement",
                "greeting": greeting,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send engagement message to user {user_id}: {e}")
            return False
    
    async def send_robot_status(self, user_id: str, robot_status: Dict[str, Any]) -> bool:
        try:
            message = {
                "type": "robot_status",
                "status": robot_status,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message_to_user(user_id, message)
        except Exception as e:
            logger.error(f"Failed to send robot status to user {user_id}: {e}")
            return False
    
    async def broadcast_to_group(self, group_name: str, message: Dict[str, Any]) -> bool:
        try:
            # This would broadcast to a SignalR group
            logger.info(f"Broadcast to group {group_name}: {message.get('type', 'unknown')}")
            return True
        except Exception as e:
            logger.error(f"Failed to broadcast to group {group_name}: {e}")
            return False
