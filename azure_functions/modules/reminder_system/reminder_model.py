"""
Reminder Model - Reminder data models and functionality
Handles reminder data structures and operations
"""
from typing import Optional, Dict, Any
from datetime import datetime, date, time
from pydantic import BaseModel, Field
import uuid


class ReminderItem(BaseModel):
    """
    Reminder Item Model - Reminder data structure
    Handles reminder properties and operations
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    date: date
    time: time
    is_daily: bool = False
    is_completed: bool = False
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    @property
    def display_date(self) -> str:
        """
        Get display date string
        """
        if self.is_daily:
            return "Daily"
        
        today = date.today()
        tomorrow = date.today().replace(day=today.day + 1)
        
        if self.date == today:
            return "Today"
        elif self.date == tomorrow:
            return "Tomorrow"
        else:
            return self.date.strftime("%B %d, %Y")
    
    @property
    def relative_date_string(self) -> str:
        """
        Get relative date string for grouping
        """
        if self.is_daily:
            return "Daily"
        
        today = date.today()
        tomorrow = date.today().replace(day=today.day + 1)
        
        if self.date == today:
            return "Today"
        elif self.date == tomorrow:
            return "Tomorrow"
        else:
            return self.date.strftime("%B %d, %Y")
    
    @property
    def display_time(self) -> str:
        """
        Get display time string
        """
        return self.time.strftime("%I:%M %p")
    
    @property
    def full_datetime(self) -> datetime:
        """
        Get full datetime combining date and time
        """
        return datetime.combine(self.date, self.time)
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        """
        Convert to database-compatible dictionary
        """
        return {
            "id": self.id,
            "title": self.title,
            "date": self.date.isoformat(),
            "time": self.time.isoformat(),
            "is_daily": self.is_daily,
            "is_completed": self.is_completed,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "ReminderItem":
        """
        Create ReminderItem instance from database data
        """
        def parse_date(date_str: str) -> date:
            if not date_str:
                return date.today()
            try:
                return datetime.fromisoformat(date_str).date()
            except ValueError:
                return date.today()
        
        def parse_time(time_str: str) -> time:
            if not time_str:
                return time(9, 0)  # Default to 9:00 AM
            try:
                return datetime.fromisoformat(time_str).time()
            except ValueError:
                return time(9, 0)
        
        def parse_datetime(dt_str: str) -> datetime:
            if not dt_str:
                return datetime.now()
            try:
                return datetime.fromisoformat(dt_str)
            except ValueError:
                return datetime.now()
        
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            title=data.get("title", ""),
            date=parse_date(data.get("date", "")),
            time=parse_time(data.get("time", "")),
            is_daily=data.get("is_daily", False),
            is_completed=data.get("is_completed", False),
            created_at=parse_datetime(data.get("created_at", "")),
            updated_at=parse_datetime(data.get("updated_at", ""))
        )
    
    def mark_completed(self) -> None:
        """
        Mark reminder as completed
        """
        self.is_completed = True
        self.updated_at = datetime.now()
    
    def mark_incomplete(self) -> None:
        """
        Mark reminder as incomplete
        """
        self.is_completed = False
        self.updated_at = datetime.now()
    
    def update_title(self, new_title: str) -> None:
        """
        Update reminder title
        """
        self.title = new_title
        self.updated_at = datetime.now()
    
    def update_datetime(self, new_date: date, new_time: time) -> None:
        """
        Update reminder date and time
        """
        self.date = new_date
        self.time = new_time
        self.updated_at = datetime.now()
