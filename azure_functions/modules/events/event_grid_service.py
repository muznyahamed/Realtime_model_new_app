import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import httpx
from azure.eventgrid import EventGridEvent
from azure.eventgrid import EventGridPublisherClient
from azure.core.credentials import AzureKeyCredential

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class EventGridService:
    def __init__(self):
        self.endpoint = AppConfiguration.EVENT_GRID_TOPIC_ENDPOINT
        self.key = AppConfiguration.EVENT_GRID_KEY
        self.credential = AzureKeyCredential(self.key)
        self.publisher = EventGridPublisherClient(
            endpoint=self.endpoint,
            credential=self.credential
        )
    
    async def publish_user_event(self, user_id: str, event_type: str, data: Dict[str, Any]) -> bool:
        try:
            event = EventGridEvent(
                subject=f"users/{user_id}",
                data=data,
                event_type=event_type,
                data_version="1.0"
            )
            
            self.publisher.send([event])
            logger.info(f"Event published: {event_type} for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to publish event {event_type} for user {user_id}: {e}")
            return False
    
    async def publish_chat_event(self, user_id: str, chat_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "message": chat_data.get("message", ""),
                "timestamp": datetime.now().isoformat(),
                "message_type": chat_data.get("type", "text")
            }
            
            return await self.publish_user_event(user_id, "chat.message.created", event_data)
        except Exception as e:
            logger.error(f"Failed to publish chat event for user {user_id}: {e}")
            return False
    
    async def publish_reminder_event(self, user_id: str, reminder_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "reminder_id": reminder_data.get("id"),
                "title": reminder_data.get("title", ""),
                "scheduled_time": reminder_data.get("scheduled_time"),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "reminder.created", event_data)
        except Exception as e:
            logger.error(f"Failed to publish reminder event for user {user_id}: {e}")
            return False
    
    async def publish_knowledge_event(self, user_id: str, knowledge_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "category": knowledge_data.get("category", ""),
                "content": knowledge_data.get("content", ""),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "knowledge.updated", event_data)
        except Exception as e:
            logger.error(f"Failed to publish knowledge event for user {user_id}: {e}")
            return False
    
    async def publish_audio_event(self, user_id: str, audio_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "audio_url": audio_data.get("audio_url", ""),
                "text": audio_data.get("text", ""),
                "duration": audio_data.get("duration", 0),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "audio.processed", event_data)
        except Exception as e:
            logger.error(f"Failed to publish audio event for user {user_id}: {e}")
            return False
    
    async def publish_engagement_event(self, user_id: str, engagement_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "engagement_type": engagement_data.get("type", ""),
                "message": engagement_data.get("message", ""),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "engagement.triggered", event_data)
        except Exception as e:
            logger.error(f"Failed to publish engagement event for user {user_id}: {e}")
            return False
    
    async def publish_robot_event(self, user_id: str, robot_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "robot_id": robot_data.get("robot_id", ""),
                "interaction_type": robot_data.get("type", ""),
                "data": robot_data.get("data", {}),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "robot.interaction", event_data)
        except Exception as e:
            logger.error(f"Failed to publish robot event for user {user_id}: {e}")
            return False
    
    async def publish_notification_event(self, user_id: str, notification_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "notification_type": notification_data.get("type", ""),
                "title": notification_data.get("title", ""),
                "body": notification_data.get("body", ""),
                "scheduled_time": notification_data.get("scheduled_time"),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "notification.scheduled", event_data)
        except Exception as e:
            logger.error(f"Failed to publish notification event for user {user_id}: {e}")
            return False
    
    async def publish_health_event(self, user_id: str, health_data: Dict[str, Any]) -> bool:
        try:
            event_data = {
                "user_id": user_id,
                "health_category": health_data.get("category", ""),
                "content": health_data.get("content", ""),
                "priority": health_data.get("priority", "normal"),
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.publish_user_event(user_id, "health.updated", event_data)
        except Exception as e:
            logger.error(f"Failed to publish health event for user {user_id}: {e}")
            return False
