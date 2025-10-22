"""
Reminder Parser - Natural language reminder parsing functionality
Handles parsing reminders from user text input
"""
import logging
import re
from typing import List, Dict, Any, Optional
from datetime import datetime, date, time, timedelta

from .reminder_model import ReminderItem

logger = logging.getLogger(__name__)


class ReminderParser:
    """
    Reminder Parser - Natural language reminder parsing class
    Handles parsing reminders from user text input
    """
    
    def __init__(self, openai_service=None):
        self.openai_service = openai_service
    
    async def parse_reminder_from_text(self, text: str) -> Optional[ReminderItem]:
        """
        Parse reminder from natural language text
        """
        try:
            # Extract date and time information
            parsed_date, parsed_time, is_daily = self._extract_datetime(text)
            
            if not parsed_date or not parsed_time:
                return None
            
            # Generate a better title using OpenAI
            title = await self._generate_reminder_title(text)
            
            # Create reminder item
            reminder = ReminderItem(
                title=title,
                date=parsed_date,
                time=parsed_time,
                is_daily=is_daily
            )
            
            logger.info(f"Parsed reminder: {title} at {parsed_date} {parsed_time}")
            return reminder
            
        except Exception as e:
            logger.error(f"Failed to parse reminder from text: {e}")
            return None
    
    def _extract_datetime(self, text: str) -> tuple[Optional[date], Optional[time], bool]:
        """
        Extract date and time from text
        """
        try:
            text_lower = text.lower()
            today = date.today()
            tomorrow = today + timedelta(days=1)
            
            # Check for daily reminders
            is_daily = any(word in text_lower for word in ["daily", "every day", "everyday"])
            
            # Extract date
            parsed_date = None
            if "today" in text_lower:
                parsed_date = today
            elif "tomorrow" in text_lower:
                parsed_date = tomorrow
            else:
                # Try to parse specific dates
                parsed_date = self._parse_specific_date(text)
                if not parsed_date:
                    parsed_date = today  # Default to today
            
            # Extract time
            parsed_time = self._extract_time(text)
            if not parsed_time:
                parsed_time = time(9, 0)  # Default to 9:00 AM
            
            return parsed_date, parsed_time, is_daily
            
        except Exception as e:
            logger.error(f"Failed to extract datetime from text: {e}")
            return None, None, False
    
    def _parse_specific_date(self, text: str) -> Optional[date]:
        """
        Parse specific date from text
        """
        try:
            # Common date patterns
            date_patterns = [
                r'(\d{1,2})/(\d{1,2})/(\d{4})',  # MM/DD/YYYY
                r'(\d{1,2})-(\d{1,2})-(\d{4})',  # MM-DD-YYYY
                r'(\d{4})-(\d{1,2})-(\d{1,2})',  # YYYY-MM-DD
                r'(\d{1,2})/(\d{1,2})/(\d{2})',  # MM/DD/YY
                r'(\d{1,2})-(\d{1,2})-(\d{2})',  # MM-DD-YY
            ]
            
            for pattern in date_patterns:
                match = re.search(pattern, text)
                if match:
                    groups = match.groups()
                    if len(groups) == 3:
                        try:
                            if len(groups[2]) == 2:  # Two-digit year
                                year = int("20" + groups[2])
                            else:
                                year = int(groups[2])
                            
                            month = int(groups[0])
                            day = int(groups[1])
                            
                            # Handle different date formats
                            if len(groups[0]) == 4:  # YYYY-MM-DD format
                                year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
                            
                            return date(year, month, day)
                        except ValueError:
                            continue
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to parse specific date: {e}")
            return None
    
    def _extract_time(self, text: str) -> Optional[time]:
        """
        Extract time from text
        """
        try:
            # Time patterns
            time_patterns = [
                r'(\d{1,2}):(\d{2})\s*(am|pm)',  # 12:30 PM
                r'(\d{1,2})\s*(am|pm)',  # 3 PM
                r'(\d{1,2}):(\d{2})',  # 14:30
                r'at\s+(\d{1,2}):(\d{2})',  # at 3:30
                r'at\s+(\d{1,2})\s*(am|pm)',  # at 3 PM
            ]
            
            for pattern in time_patterns:
                match = re.search(pattern, text.lower())
                if match:
                    groups = match.groups()
                    try:
                        if len(groups) == 2:  # Hour and AM/PM
                            hour = int(groups[0])
                            am_pm = groups[1]
                            
                            if am_pm == 'pm' and hour != 12:
                                hour += 12
                            elif am_pm == 'am' and hour == 12:
                                hour = 0
                            
                            return time(hour, 0)
                        
                        elif len(groups) == 3:  # Hour, minute, and AM/PM
                            hour = int(groups[0])
                            minute = int(groups[1])
                            am_pm = groups[2]
                            
                            if am_pm == 'pm' and hour != 12:
                                hour += 12
                            elif am_pm == 'am' and hour == 12:
                                hour = 0
                            
                            return time(hour, minute)
                        
                        elif len(groups) == 2 and ':' in text:  # Hour:minute
                            hour = int(groups[0])
                            minute = int(groups[1])
                            return time(hour, minute)
                            
                    except ValueError:
                        continue
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to extract time: {e}")
            return None
    
    async def _generate_reminder_title(self, reminder_text: str) -> str:
        """
        Generate a better title for a reminder
        """
        try:
            if self.openai_service:
                return await self.openai_service.generate_reminder_title(reminder_text)
            else:
                # Fallback to simple title extraction
                return reminder_text[:50] + "..." if len(reminder_text) > 50 else reminder_text
                
        except Exception as e:
            logger.error(f"Failed to generate reminder title: {e}")
            return reminder_text[:50] + "..." if len(reminder_text) > 50 else reminder_text
    
    async def regenerate_all_titles(self, reminders: List[ReminderItem]) -> List[ReminderItem]:
        """
        Regenerate all reminder titles using AI
        """
        try:
            updated_reminders = []
            for reminder in reminders:
                new_title = await self._generate_reminder_title(reminder.title)
                if new_title != reminder.title:
                    reminder.update_title(new_title)
                updated_reminders.append(reminder)
            
            logger.info(f"Regenerated {len(updated_reminders)} reminder titles")
            return updated_reminders
            
        except Exception as e:
            logger.error(f"Failed to regenerate reminder titles: {e}")
            return reminders
