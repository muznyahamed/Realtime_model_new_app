"""
Knowledge Manager - Knowledge management functionality
Handles user knowledge storage, retrieval, and processing
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date
import re

from .knowledge_model import KnowledgeFile, Memory
from ..user_management.user_model import ChatMessage

logger = logging.getLogger(__name__)


class KnowledgeManager:
    """
    Knowledge Manager - Knowledge management class
    Handles user knowledge storage, retrieval, and processing
    """
    
    def __init__(self, firebase_service=None):
        self.knowledge_file = KnowledgeFile()
        self.recent_contextual_responses: Dict[str, datetime] = {}
        self.scheduled_follow_ups: set = set()
        self.firebase_service = firebase_service
    
    async def load_knowledge_file(self, user_id: str) -> KnowledgeFile:
        """
        Load knowledge file for user
        """
        try:
            if self.firebase_service:
                self.knowledge_file = await self.firebase_service.load_knowledge_file(user_id)
            logger.info(f"Knowledge file loaded for user {user_id}")
            return self.knowledge_file
        except Exception as e:
            logger.error(f"Failed to load knowledge file for user {user_id}: {e}")
            return KnowledgeFile()
    
    async def save_knowledge_file(self, user_id: str) -> bool:
        """
        Save knowledge file for user
        """
        try:
            if self.firebase_service:
                success = await self.firebase_service.save_knowledge_file(user_id, self.knowledge_file)
                if success:
                    logger.info(f"Knowledge file saved for user {user_id}")
                return success
            return True
        except Exception as e:
            logger.error(f"Failed to save knowledge file for user {user_id}: {e}")
            return False
    
    async def update_today_events(self, user_id: str) -> None:
        """
        Update today's events and move matching events from upcoming to today
        Update today's events in knowledge file
        """
        try:
            today = date.today()
            
            # Clear previous day's today content and prepare for new day
            self.knowledge_file.today = ""
            self.knowledge_file.today_last_updated = datetime.now()
            
            today_events = []
            updated_upcoming_events = []
            
            # Process events from upcoming category and move today's events to today category
            for line in self.knowledge_file.events.split('\n'):
                line = line.strip()
                if line:
                    parsed_date = self._parse_date(line)
                    if parsed_date and parsed_date.date() == today:
                        today_events.append(line)
                    else:
                        updated_upcoming_events.append(line)
            
            # Update both today and upcoming categories
            self.knowledge_file.today = '\n'.join(today_events)
            self.knowledge_file.today_last_updated = datetime.now()
            self.knowledge_file.events = '\n'.join(updated_upcoming_events)
            self.knowledge_file.events_last_updated = datetime.now()
            
            # Save changes
            await self.save_knowledge_file(user_id)
            logger.info("Today's events updated successfully")
            
        except Exception as e:
            logger.error(f"Failed to update today's events: {e}")
    
    def _parse_date(self, text: str) -> Optional[datetime]:
        """
        Parse date from text
        """
        try:
            text_lower = text.lower()
            
            if "today" in text_lower:
                return datetime.now()
            if "tomorrow" in text_lower:
                return datetime.now().replace(day=datetime.now().day + 1)
            
            # Try various date formats
            date_formats = [
                "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%m-%d-%y",
                "%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"
            ]
            
            words = text.split()
            for word in words:
                cleaned_word = word.strip('.,!?')
                for fmt in date_formats:
                    try:
                        return datetime.strptime(cleaned_word, fmt)
                    except ValueError:
                        continue
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to parse date from text '{text}': {e}")
            return None
    
    async def generate_contextual_response(self, message: str) -> str:
        """
        Generate contextual response based on knowledge file
        """
        try:
            message_lower = message.lower()
            
            # Check for recent contextual responses to avoid repetition
            if message in self.recent_contextual_responses:
                last_response_time = self.recent_contextual_responses[message]
                if (datetime.now() - last_response_time).total_seconds() < 300:  # 5 minutes
                    return "I understand. How can I help you today?"
            
            # Check for schedule-related queries
            if any(word in message_lower for word in ["schedule", "today", "tomorrow", "appointment", "meeting"]):
                today_content = self.knowledge_file.today
                if today_content.strip():
                    self.recent_contextual_responses[message] = datetime.now()
                    return f"Here's what you have today: {today_content}"
                else:
                    self.recent_contextual_responses[message] = datetime.now()
                    return "You don't have any scheduled events today."
            
            # Check for health-related queries
            if any(word in message_lower for word in ["health", "medication", "doctor", "symptoms"]):
                health_content = self.knowledge_file.health
                if health_content.strip():
                    self.recent_contextual_responses[message] = datetime.now()
                    return f"Based on your health information: {health_content}"
                else:
                    self.recent_contextual_responses[message] = datetime.now()
                    return "I don't have specific health information stored. Would you like to share any health concerns?"
            
            # Check for family-related queries
            if any(word in message_lower for word in ["family", "children", "spouse", "parents"]):
                family_content = self.knowledge_file.family
                if family_content.strip():
                    self.recent_contextual_responses[message] = datetime.now()
                    return f"Here's what I know about your family: {family_content}"
                else:
                    self.recent_contextual_responses[message] = datetime.now()
                    return "I don't have family information stored. Would you like to share some details?"
            
            # Check for activity-related queries
            if any(word in message_lower for word in ["activity", "hobby", "exercise", "work"]):
                activities_content = self.knowledge_file.activities
                if activities_content.strip():
                    self.recent_contextual_responses[message] = datetime.now()
                    return f"Here are your activities: {activities_content}"
                else:
                    self.recent_contextual_responses[message] = datetime.now()
                    return "I don't have information about your activities. Would you like to share some details?"
            
            return "I understand. How can I help you today?"
            
        except Exception as e:
            logger.error(f"Failed to generate contextual response: {e}")
            return "I understand. How can I help you today?"
    
    async def process_end_of_conversation(self, user_id: str, conversation: List[ChatMessage]) -> None:
        """
        Process end of conversation and update knowledge file
        """
        try:
            if not conversation:
                return
            
            # Extract key information from conversation
            user_messages = [msg.content for msg in conversation if msg.role == "user"]
            
            # Process user messages for knowledge extraction
            for message in user_messages:
                await self._extract_knowledge_from_message(message)
            
            # Save updated knowledge file
            await self.save_knowledge_file(user_id)
            logger.info("End of conversation processed successfully")
            
        except Exception as e:
            logger.error(f"Failed to process end of conversation: {e}")
    
    async def _extract_knowledge_from_message(self, message: str) -> None:
        """
        Extract knowledge from user message
        """
        try:
            message_lower = message.lower()
            
            # Extract health information
            if any(word in message_lower for word in ["health", "medication", "doctor", "symptoms", "condition"]):
                if not self.knowledge_file.health.strip():
                    self.knowledge_file.health = message
                else:
                    self.knowledge_file.health += f"\n{message}"
                self.knowledge_file.health_last_updated = datetime.now()
            
            # Extract family information
            elif any(word in message_lower for word in ["family", "children", "spouse", "parents", "sibling"]):
                if not self.knowledge_file.family.strip():
                    self.knowledge_file.family = message
                else:
                    self.knowledge_file.family += f"\n{message}"
                self.knowledge_file.family_last_updated = datetime.now()
            
            # Extract activity information
            elif any(word in message_lower for word in ["activity", "hobby", "exercise", "work", "job"]):
                if not self.knowledge_file.activities.strip():
                    self.knowledge_file.activities = message
                else:
                    self.knowledge_file.activities += f"\n{message}"
                self.knowledge_file.activities_last_updated = datetime.now()
            
            # Extract event information
            elif any(word in message_lower for word in ["event", "appointment", "meeting", "schedule"]):
                if not self.knowledge_file.events.strip():
                    self.knowledge_file.events = message
                else:
                    self.knowledge_file.events += f"\n{message}"
                self.knowledge_file.events_last_updated = datetime.now()
            
            # Extract emotional information
            elif any(word in message_lower for word in ["feel", "emotion", "mood", "stress", "anxiety", "happy", "sad"]):
                if not self.knowledge_file.emotional.strip():
                    self.knowledge_file.emotional = message
                else:
                    self.knowledge_file.emotional += f"\n{message}"
                self.knowledge_file.emotional_last_updated = datetime.now()
            
            # Extract personal information
            elif any(word in message_lower for word in ["personal", "about me", "myself", "personality"]):
                if not self.knowledge_file.personal.strip():
                    self.knowledge_file.personal = message
                else:
                    self.knowledge_file.personal += f"\n{message}"
                self.knowledge_file.personal_last_updated = datetime.now()
            
            # Extract communication preferences
            elif any(word in message_lower for word in ["prefer", "like", "communication", "style"]):
                if not self.knowledge_file.communication.strip():
                    self.knowledge_file.communication = message
                else:
                    self.knowledge_file.communication += f"\n{message}"
                self.knowledge_file.communication_last_updated = datetime.now()
            
            # Extract current concerns
            elif any(word in message_lower for word in ["concern", "worry", "problem", "issue", "need help"]):
                if not self.knowledge_file.current_concerns.strip():
                    self.knowledge_file.current_concerns = message
                else:
                    self.knowledge_file.current_concerns += f"\n{message}"
                self.knowledge_file.current_concerns_last_updated = datetime.now()
            
        except Exception as e:
            logger.error(f"Failed to extract knowledge from message: {e}")
    
    def clear_all_data(self) -> None:
        """
        Clear all knowledge data
        """
        self.knowledge_file = KnowledgeFile()
        self.recent_contextual_responses.clear()
        self.scheduled_follow_ups.clear()
        logger.info("All knowledge data cleared")
    
    def get_knowledge_summary(self) -> Dict[str, Any]:
        """
        Get summary of knowledge file
        """
        return {
            "total_categories": 9,
            "non_empty_categories": self.knowledge_file.get_non_empty_category_count(),
            "last_updated": max([
                self.knowledge_file.personal_last_updated,
                self.knowledge_file.family_last_updated,
                self.knowledge_file.health_last_updated,
                self.knowledge_file.activities_last_updated,
                self.knowledge_file.events_last_updated,
                self.knowledge_file.today_last_updated,
                self.knowledge_file.emotional_last_updated,
                self.knowledge_file.communication_last_updated,
                self.knowledge_file.current_concerns_last_updated
            ]).isoformat(),
            "is_empty": self.knowledge_file.is_empty()
        }
