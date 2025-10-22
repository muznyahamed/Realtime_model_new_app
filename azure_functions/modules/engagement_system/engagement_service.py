"""
Engagement Service
Maintains all functionality and logic
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, time
import asyncio

from .engagement_model import TemplateItem, UserPreferences, ExtractedEvent
from ..knowledge_system.knowledge_model import KnowledgeFile

logger = logging.getLogger(__name__)


class EngagementService:
    """
    Engagement Service
    Maintains all functionality and logic
    """
    
    def __init__(self, firebase_service=None):
        self.is_system_active = False
        self.templates: List[TemplateItem] = []
        self.user_preferences = UserPreferences.default()
        self.firebase_service = firebase_service
    
    async def load_templates(self, user_id: str) -> List[TemplateItem]:
        """
        Load engagement templates
        """
        try:
            if self.firebase_service:
                self.templates = await self.firebase_service.load_templates(user_id)
            if not self.templates:
                # Create default templates
                self.templates = self._create_default_templates()
                if self.firebase_service:
                    await self.firebase_service.save_templates(user_id, self.templates)
            logger.info(f"Templates loaded for user {user_id}")
            return self.templates
        except Exception as e:
            logger.error(f"Failed to load templates for user {user_id}: {e}")
            return self._create_default_templates()
    
    async def load_user_preferences(self, user_id: str) -> UserPreferences:
        """
        Load user preferences
        """
        try:
            if self.firebase_service:
                self.user_preferences = await self.firebase_service.load_user_preferences(user_id)
            if not self.user_preferences:
                self.user_preferences = UserPreferences.default()
                if self.firebase_service:
                    await self.firebase_service.save_user_preferences(user_id, self.user_preferences)
            logger.info(f"User preferences loaded for user {user_id}")
            return self.user_preferences
        except Exception as e:
            logger.error(f"Failed to load user preferences for user {user_id}: {e}")
            return UserPreferences.default()
    
    def _create_default_templates(self) -> List[TemplateItem]:
        """
        Create default engagement templates
        """
        return [
            TemplateItem(
                id="good_morning",
                type="greeting",
                title="Good Morning",
                message="Good morning {userName}! Are you excited to start your day?",
                variables=["userName"]
            ),
            TemplateItem(
                id="good_evening",
                type="greeting",
                title="Good Evening",
                message="Good evening {userName}! How was your day?",
                variables=["userName"]
            ),
            TemplateItem(
                id="medication_reminder",
                type="reminder",
                title="Medication Reminder",
                message="It's time to take your medication. Don't forget!",
                variables=[]
            ),
            TemplateItem(
                id="appointment_reminder",
                type="reminder",
                title="Appointment Reminder",
                message="You have an appointment coming up. Make sure you're prepared!",
                variables=[]
            ),
            TemplateItem(
                id="daily_check_in",
                type="notification",
                title="Daily Check-in",
                message="How are you feeling today? Is there anything I can help you with?",
                variables=[]
            )
        ]
    
    async def generate_personalized_greeting(
        self, 
        template_id: str, 
        user_name: str, 
        knowledge_file: KnowledgeFile
    ) -> str:
        """
        Generate personalized greeting based on template and knowledge
        """
        try:
            template = self._get_template_by_id(template_id)
            if not template:
                return f"Hello {user_name}!"
            
            if template_id == "good_morning":
                return await self._build_morning_message(user_name, knowledge_file)
            elif template_id == "good_evening":
                return await self._build_evening_message(user_name, knowledge_file)
            else:
                return template.personalize_message(user_name)
                
        except Exception as e:
            logger.error(f"Failed to generate personalized greeting: {e}")
            return f"Hello {user_name}!"
    
    async def _build_morning_message(self, user_name: str, knowledge_file: KnowledgeFile) -> str:
        """
        Build morning message with today's events and concerns
        """
        try:
            message = f"Good morning {user_name}!"
            
            # Add today's events
            today_events = self._parse_content_lines(knowledge_file.today)
            if today_events:
                message += f" You have {len(today_events)} event(s) today: {', '.join(today_events[:3])}"
                if len(today_events) > 3:
                    message += f" and {len(today_events) - 3} more."
            
            # Add current concerns
            concerns = self._parse_content_lines(knowledge_file.current_concerns)
            if concerns:
                message += f" I remember you mentioned: {concerns[0]}"
            
            # Add health reminders
            health_content = knowledge_file.health
            if "medication" in health_content.lower():
                message += " Don't forget to take your medication today!"
            
            return message
            
        except Exception as e:
            logger.error(f"Failed to build morning message: {e}")
            return f"Good morning {user_name}!"
    
    async def _build_evening_message(self, user_name: str, knowledge_file: KnowledgeFile) -> str:
        """
        Build evening message with reflection and tomorrow's preparation
        """
        try:
            message = f"Good evening {user_name}!"
            
            # Add reflection on the day
            message += " How was your day today?"
            
            # Add tomorrow's events
            tomorrow_events = self._parse_content_lines(knowledge_file.events)
            if tomorrow_events:
                message += f" You have {len(tomorrow_events)} event(s) coming up: {', '.join(tomorrow_events[:2])}"
                if len(tomorrow_events) > 2:
                    message += f" and {len(tomorrow_events) - 2} more."
            
            # Add health check-in
            health_content = knowledge_file.health
            if health_content.strip():
                message += " How are you feeling? Is there anything health-related you'd like to discuss?"
            
            return message
            
        except Exception as e:
            logger.error(f"Failed to build evening message: {e}")
            return f"Good evening {user_name}!"
    
    def _parse_content_lines(self, content: str) -> List[str]:
        """
        Parse content into lines
        """
        if not content:
            return []
        lines = content.split('\n')
        return [line.strip() for line in lines if line.strip()]
    
    def _get_template_by_id(self, template_id: str) -> Optional[TemplateItem]:
        """
        Get template by ID
        """
        for template in self.templates:
            if template.id == template_id:
                return template
        return None
    
    async def start_system(self, user_id: str) -> bool:
        """
        Start engagement system
        """
        try:
            if self.is_system_active:
                return True
            
            # Load templates and preferences
            await self.load_templates(user_id)
            await self.load_user_preferences(user_id)
            
            if self.user_preferences.is_system_enabled:
                self.is_system_active = True
                logger.info(f"Engagement system started for user {user_id}")
                return True
            else:
                logger.info(f"Engagement system disabled for user {user_id}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to start engagement system: {e}")
            return False
    
    async def stop_system(self) -> None:
        """
        Stop engagement system
        """
        self.is_system_active = False
        logger.info("Engagement system stopped")
    
    async def toggle_system_enabled(self, user_id: str) -> bool:
        """
        Toggle system enabled status
        """
        try:
            self.user_preferences.is_system_enabled = not self.user_preferences.is_system_enabled
            if self.firebase_service:
                await self.firebase_service.save_user_preferences(user_id, self.user_preferences)
            
            if self.user_preferences.is_system_enabled:
                await self.start_system(user_id)
            else:
                await self.stop_system()
            
            logger.info(f"Engagement system toggled to {self.user_preferences.is_system_enabled}")
            return self.user_preferences.is_system_enabled
            
        except Exception as e:
            logger.error(f"Failed to toggle engagement system: {e}")
            return False
    
    async def update_notification_time(
        self, 
        user_id: str, 
        time_type: str, 
        hour: int, 
        minute: int
    ) -> bool:
        """
        Update notification time
        """
        try:
            time_str = f"{hour:02d}:{minute:02d}"
            
            if time_type == "morning":
                self.user_preferences.morning_notification_time = time_str
            elif time_type == "evening":
                self.user_preferences.evening_notification_time = time_str
            else:
                return False
            
            if self.firebase_service:
                await self.firebase_service.save_user_preferences(user_id, self.user_preferences)
            logger.info(f"Notification time updated: {time_type} = {time_str}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update notification time: {e}")
            return False
    
    async def schedule_follow_up(
        self, 
        user_id: str, 
        message: str, 
        delay_hours: int = 24
    ) -> bool:
        """
        Schedule a follow-up message
        """
        try:
            # This would integrate with a scheduling system
            # For now, just log the follow-up
            logger.info(f"Follow-up scheduled for user {user_id}: {message} (in {delay_hours} hours)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule follow-up: {e}")
            return False
    
    def get_engagement_status(self) -> Dict[str, Any]:
        """
        Get engagement system status
        """
        return {
            "is_system_active": self.is_system_active,
            "is_enabled": self.user_preferences.is_system_enabled,
            "morning_time": self.user_preferences.morning_notification_time,
            "evening_time": self.user_preferences.evening_notification_time,
            "templates_count": len(self.templates),
            "engagement_level": self.user_preferences.engagement_level
        }
