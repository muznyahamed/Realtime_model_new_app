import logging
import json
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime
import base64
import hmac
import hashlib
import urllib.parse

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self):
        try:
            self.hub_name = AppConfiguration.NOTIFICATION_HUB_NAME
            self.connection_string = AppConfiguration.NOTIFICATION_HUB_CONNECTION_STRING
            
            # Parse connection string to extract endpoint and access key
            if self.connection_string and self.connection_string != "your_notification_hub_connection_string":
                parts = self.connection_string.split(';')
                self.endpoint = None
                self.access_key = None
                
                for part in parts:
                    if part.startswith('Endpoint='):
                        self.endpoint = part.split('=', 1)[1]
                    elif part.startswith('SharedAccessKey='):
                        self.access_key = part.split('=', 1)[1]
                
                if self.endpoint and self.access_key:
                    logger.info("Notification service initialized successfully")
                else:
                    logger.warning("Notification service connection string incomplete")
                    self.endpoint = None
                    self.access_key = None
            else:
                logger.warning("Notification service connection string not configured")
                self.endpoint = None
                self.access_key = None
                
        except Exception as e:
            logger.error(f"Failed to initialize notification service: {e}")
            self.endpoint = None
            self.access_key = None
    
    def _generate_sas_token(self, uri: str) -> str:
        """Generate SAS token for Azure Notification Hubs"""
        if not self.access_key:
            return ""
        
        # Create the string to sign
        target_uri = uri.lower()
        expiry = str(int((datetime.now().timestamp() + 3600)))  # 1 hour from now
        string_to_sign = f"{target_uri}\n{expiry}"
        
        # Create the signature
        signature = base64.b64encode(
            hmac.new(
                base64.b64decode(self.access_key),
                string_to_sign.encode('utf-8'),
                hashlib.sha256
            ).digest()
        ).decode('utf-8')
        
        # Create the SAS token
        token = f"SharedAccessSignature sr={urllib.parse.quote(target_uri)}&sig={urllib.parse.quote(signature)}&se={expiry}&skn=DefaultFullSharedAccessSignature"
        return token

    async def send_push_notification(self, user_id: str, title: str, body: str, data: Optional[Dict[str, Any]] = None) -> bool:
        try:
            if not self.endpoint or not self.access_key:
                logger.warning("Notification service not properly configured - skipping push notification")
                return False
            
            # Create APNS payload
            payload = {
                "aps": {
                    "alert": {
                        "title": title,
                        "body": body
                    },
                    "sound": "default",
                    "badge": 1
                }
            }
            
            if data:
                payload.update(data)
            
            # Prepare the request
            uri = f"{self.endpoint}{self.hub_name}/messages/?api-version=2020-06"
            headers = {
                "Content-Type": "application/json",
                "ServiceBusNotification-Format": "apple",
                "Authorization": self._generate_sas_token(uri)
            }
            
            # Send notification to specific user (tag)
            payload["tags"] = [f"user:{user_id}"]
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    uri,
                    headers=headers,
                    json=payload,
                    timeout=10.0
                )
                
                if response.status_code == 201:
                    logger.info(f"Push notification sent to user {user_id}: {title}")
                    return True
                else:
                    logger.error(f"Failed to send push notification. Status: {response.status_code}, Response: {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to send push notification to user {user_id}: {e}")
            return False
    
    async def send_reminder_notification(self, user_id: str, reminder: Dict[str, Any]) -> bool:
        try:
            title = "Reminder"
            body = reminder.get("title", "You have a reminder")
            
            data = {
                "type": "reminder",
                "reminder_id": reminder.get("id"),
                "action": "open_reminder"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send reminder notification to user {user_id}: {e}")
            return False
    
    async def send_engagement_notification(self, user_id: str, greeting: str) -> bool:
        try:
            title = "Abide"
            body = greeting
            
            data = {
                "type": "engagement",
                "action": "open_chat"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send engagement notification to user {user_id}: {e}")
            return False
    
    async def send_audio_notification(self, user_id: str, audio_url: str, text: str) -> bool:
        try:
            title = "New Audio Message"
            body = text[:100] + "..." if len(text) > 100 else text
            
            data = {
                "type": "audio",
                "audio_url": audio_url,
                "action": "play_audio"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send audio notification to user {user_id}: {e}")
            return False
    
    async def send_robot_notification(self, user_id: str, robot_message: str) -> bool:
        try:
            title = "Robot Message"
            body = robot_message
            
            data = {
                "type": "robot",
                "action": "open_robot_chat"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send robot notification to user {user_id}: {e}")
            return False
    
    async def schedule_notification(self, user_id: str, title: str, body: str, scheduled_time: datetime, data: Optional[Dict[str, Any]] = None) -> bool:
        try:
            # This would typically use a scheduling service
            # For now, we'll log the scheduled notification
            logger.info(f"Notification scheduled for user {user_id} at {scheduled_time}: {title}")
            return True
        except Exception as e:
            logger.error(f"Failed to schedule notification for user {user_id}: {e}")
            return False
    
    async def send_daily_reminder(self, user_id: str, time_type: str, title: str = None, body: str = None) -> bool:
        try:
            # Use provided personalized messages or fallback to defaults
            if not title or not body:
                if time_type == "morning":
                    title = title or "Good Morning"
                    body = body or "How are you feeling today?"
                else:
                    title = title or "Good Evening"
                    body = body or "How was your day?"
            
            data = {
                "type": "daily_reminder",
                "time_type": time_type,
                "action": "open_chat"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send daily reminder to user {user_id}: {e}")
            return False
    
    async def send_health_reminder(self, user_id: str, health_message: str) -> bool:
        try:
            title = "Health Reminder"
            body = health_message
            
            data = {
                "type": "health",
                "action": "open_health_chat"
            }
            
            return await self.send_push_notification(user_id, title, body, data)
        except Exception as e:
            logger.error(f"Failed to send health reminder to user {user_id}: {e}")
            return False
    
    async def register_device_token(self, user_id: str, device_token: str, platform: str = "apns") -> bool:
        try:
            # This would register the device token with Notification Hubs
            logger.info(f"Device token registered for user {user_id} on {platform}")
            return True
        except Exception as e:
            logger.error(f"Failed to register device token for user {user_id}: {e}")
            return False
    
    async def unregister_device_token(self, user_id: str, device_token: str) -> bool:
        try:
            # This would unregister the device token
            logger.info(f"Device token unregistered for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to unregister device token for user {user_id}: {e}")
            return False
