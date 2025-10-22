"""
Reminder Service - Reminder management functionality
Handles reminder CRUD operations and business logic
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date, time, timedelta
import asyncio

from .reminder_model import ReminderItem
from .reminder_parser import ReminderParser

logger = logging.getLogger(__name__)


class ReminderService:
    """
    Reminder Service - Reminder management class
    Handles reminder CRUD operations and business logic
    """
    
    def __init__(self, firebase_service=None, openai_service=None):
        self.reminders: List[ReminderItem] = []
        self.firebase_service = firebase_service
        self.reminder_parser = ReminderParser(openai_service)
    
    async def load_reminders(self, user_id: str) -> List[ReminderItem]:
        """
        Load reminders for user
        """
        try:
            if self.firebase_service:
                self.reminders = await self.firebase_service.load_reminders(user_id)
            logger.info(f"Reminders loaded for user {user_id}: {len(self.reminders)} reminders")
            return self.reminders
        except Exception as e:
            logger.error(f"Failed to load reminders for user {user_id}: {e}")
            return []
    
    async def save_reminder(self, user_id: str, reminder: ReminderItem) -> bool:
        """
        Save reminder for user
        """
        try:
            if self.firebase_service:
                success = await self.firebase_service.save_reminder(user_id, reminder)
                if success:
                    # Update local list
                    existing_index = next((i for i, r in enumerate(self.reminders) if r.id == reminder.id), None)
                    if existing_index is not None:
                        self.reminders[existing_index] = reminder
                    else:
                        self.reminders.append(reminder)
                    logger.info(f"Reminder saved for user {user_id}")
                return success
            return True
        except Exception as e:
            logger.error(f"Failed to save reminder for user {user_id}: {e}")
            return False
    
    async def delete_reminder(self, user_id: str, reminder_id: str) -> bool:
        """
        Delete reminder
        """
        try:
            if self.firebase_service:
                success = await self.firebase_service.delete_reminder(user_id, reminder_id)
                if success:
                    # Remove from local list
                    self.reminders = [r for r in self.reminders if r.id != reminder_id]
                    logger.info(f"Reminder {reminder_id} deleted for user {user_id}")
                return success
            return True
        except Exception as e:
            logger.error(f"Failed to delete reminder for user {user_id}: {e}")
            return False
    
    async def create_reminder_from_chat(self, user_id: str, message: str) -> Optional[ReminderItem]:
        """
        Create reminder from chat message
        """
        try:
            reminder = await self.reminder_parser.parse_reminder_from_text(message)
            if reminder:
                success = await self.save_reminder(user_id, reminder)
                if success:
                    logger.info(f"Reminder created from chat for user {user_id}")
                    return reminder
            return None
            
        except Exception as e:
            logger.error(f"Failed to create reminder from chat: {e}")
            return None
    
    async def get_reminders_for_date(self, target_date: date) -> List[ReminderItem]:
        """
        Get reminders for a specific date
        """
        try:
            reminders = []
            for reminder in self.reminders:
                if reminder.is_daily or reminder.date == target_date:
                    reminders.append(reminder)
            return reminders
            
        except Exception as e:
            logger.error(f"Failed to get reminders for date: {e}")
            return []
    
    async def get_today_reminders(self) -> List[ReminderItem]:
        """
        Get today's reminders
        """
        return await self.get_reminders_for_date(date.today())
    
    async def get_upcoming_reminders(self, days: int = 7) -> List[ReminderItem]:
        """
        Get upcoming reminders for the next N days
        """
        try:
            today = date.today()
            end_date = today + timedelta(days=days)
            
            upcoming = []
            for reminder in self.reminders:
                if reminder.is_daily:
                    upcoming.append(reminder)
                elif today <= reminder.date <= end_date:
                    upcoming.append(reminder)
            
            # Sort by date and time
            upcoming.sort(key=lambda r: (r.date, r.time))
            return upcoming
            
        except Exception as e:
            logger.error(f"Failed to get upcoming reminders: {e}")
            return []
    
    async def mark_reminder_completed(self, user_id: str, reminder_id: str) -> bool:
        """
        Mark reminder as completed
        """
        try:
            reminder = next((r for r in self.reminders if r.id == reminder_id), None)
            if reminder:
                reminder.mark_completed()
                success = await self.save_reminder(user_id, reminder)
                if success:
                    logger.info(f"Reminder {reminder_id} marked as completed")
                return success
            return False
            
        except Exception as e:
            logger.error(f"Failed to mark reminder as completed: {e}")
            return False
    
    async def regenerate_all_titles(self, user_id: str) -> bool:
        """
        Regenerate all reminder titles using AI
        """
        try:
            updated_count = 0
            for reminder in self.reminders:
                new_title = await self.reminder_parser._generate_reminder_title(reminder.title)
                if new_title != reminder.title:
                    reminder.update_title(new_title)
                    await self.save_reminder(user_id, reminder)
                    updated_count += 1
            
            logger.info(f"Regenerated {updated_count} reminder titles")
            return True
            
        except Exception as e:
            logger.error(f"Failed to regenerate reminder titles: {e}")
            return False
    
    def get_reminder_statistics(self) -> Dict[str, Any]:
        """
        Get reminder statistics
        """
        try:
            total_reminders = len(self.reminders)
            completed_reminders = sum(1 for r in self.reminders if r.is_completed)
            daily_reminders = sum(1 for r in self.reminders if r.is_daily)
            upcoming_reminders = len([r for r in self.reminders if r.date >= date.today()])
            
            return {
                "total_reminders": total_reminders,
                "completed_reminders": completed_reminders,
                "daily_reminders": daily_reminders,
                "upcoming_reminders": upcoming_reminders,
                "completion_rate": (completed_reminders / total_reminders * 100) if total_reminders > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"Failed to get reminder statistics: {e}")
            return {}
    
    def get_grouped_reminders(self) -> Dict[str, List[ReminderItem]]:
        """
        Get reminders grouped by date
        """
        try:
            grouped = {}
            for reminder in self.reminders:
                date_key = reminder.relative_date_string
                if date_key not in grouped:
                    grouped[date_key] = []
                grouped[date_key].append(reminder)
            
            # Sort reminders within each group by time
            for date_key in grouped:
                grouped[date_key].sort(key=lambda r: r.time)
            
            return grouped
            
        except Exception as e:
            logger.error(f"Failed to get grouped reminders: {e}")
            return {}
