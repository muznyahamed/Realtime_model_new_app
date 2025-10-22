import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.servicebus.management import ServiceBusAdministrationClient

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class ServiceBusService:
    def __init__(self):
        # Try multiple ways to get the connection string
        self.connection_string = (
            AppConfiguration.SERVICE_BUS_CONNECTION_STRING or
            os.getenv("SERVICE_BUS_CONNECTION_STRING") or
        #add connection string here
        )
        
        # Check if connection string is available
        if not self.connection_string or self.connection_string.strip() == "":
            raise Exception("Service Bus connection string is not configured")
        
        try:
            self.client = ServiceBusClient.from_connection_string(self.connection_string)
            self.admin_client = ServiceBusAdministrationClient.from_connection_string(self.connection_string)
            self._initialize_queues()
            logger.info("Service Bus initialized successfully")
        except Exception as e:
            raise Exception(f"Failed to initialize Service Bus: {str(e)}")
    
    def _initialize_queues(self):
        try:
            queue_names = [
                "chat-processing",
                "reminder-processing", 
                "notification-processing",
                "audio-processing",
                "engagement-processing",
                "robot-processing"
            ]
            
            for queue_name in queue_names:
                try:
                    self.admin_client.create_queue(queue_name)
                    logger.info(f"Queue {queue_name} created or already exists")
                except Exception as e:
                    if "already exists" not in str(e):
                        logger.warning(f"Could not create queue {queue_name}: {e}")
        except Exception as e:
            logger.error(f"Failed to initialize Service Bus queues: {e}")
    
    async def send_message(self, queue_name: str, message_data: Dict[str, Any]) -> bool:
        try:
            sender = self.client.get_queue_sender(queue_name=queue_name)
            
            message = ServiceBusMessage(
                body=json.dumps(message_data).encode('utf-8'),
                content_type="application/json"
            )
            
            sender.send_messages(message)
            logger.info(f"Message sent to queue {queue_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to send message to queue {queue_name}: {e}")
            return False
    
    async def send_chat_message(self, user_id: str, chat_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "chat",
                "data": chat_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("chat-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send chat message for user {user_id}: {e}")
            return False
    
    async def send_reminder_message(self, user_id: str, reminder_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "reminder",
                "data": reminder_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("reminder-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send reminder message for user {user_id}: {e}")
            return False
    
    async def send_notification_message(self, user_id: str, notification_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "notification",
                "data": notification_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("notification-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send notification message for user {user_id}: {e}")
            return False
    
    async def send_audio_message(self, user_id: str, audio_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "audio",
                "data": audio_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("audio-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send audio message for user {user_id}: {e}")
            return False
    
    async def send_engagement_message(self, user_id: str, engagement_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "engagement",
                "data": engagement_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("engagement-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send engagement message for user {user_id}: {e}")
            return False
    
    async def send_robot_message(self, user_id: str, robot_data: Dict[str, Any]) -> bool:
        try:
            message_data = {
                "user_id": user_id,
                "type": "robot",
                "data": robot_data,
                "timestamp": datetime.now().isoformat()
            }
            
            return await self.send_message("robot-processing", message_data)
        except Exception as e:
            logger.error(f"Failed to send robot message for user {user_id}: {e}")
            return False
    
    async def receive_messages(self, queue_name: str, max_messages: int = 10) -> List[Dict[str, Any]]:
        try:
            receiver = self.client.get_queue_receiver(queue_name=queue_name)
            messages = receiver.receive_messages(max_message_count=max_messages, max_wait_time=5)
            
            message_data = []
            for message in messages:
                try:
                    data = json.loads(str(message))
                    message_data.append(data)
                    receiver.complete_message(message)
                except Exception as e:
                    logger.error(f"Failed to process message: {e}")
                    receiver.dead_letter_message(message)
            
            return message_data
        except Exception as e:
            logger.error(f"Failed to receive messages from queue {queue_name}: {e}")
            return []
    
    async def schedule_message(self, queue_name: str, message_data: Dict[str, Any], scheduled_time: datetime) -> bool:
        try:
            sender = self.client.get_queue_sender(queue_name=queue_name)
            
            message = ServiceBusMessage(
                body=json.dumps(message_data).encode('utf-8'),
                content_type="application/json"
            )
            
            sender.schedule_messages(message, scheduled_time)
            logger.info(f"Message scheduled for queue {queue_name} at {scheduled_time}")
            return True
        except Exception as e:
            logger.error(f"Failed to schedule message for queue {queue_name}: {e}")
            return False
    
    async def get_queue_properties(self, queue_name: str) -> Optional[Dict[str, Any]]:
        try:
            properties = self.admin_client.get_queue(queue_name)
            return {
                "name": properties.name,
                "message_count": properties.message_count,
                "size_in_bytes": properties.size_in_bytes,
                "max_delivery_count": properties.max_delivery_count,
                "lock_duration": str(properties.lock_duration)
            }
        except Exception as e:
            logger.error(f"Failed to get queue properties for {queue_name}: {e}")
            return None
