"""
Engagement Models
Maintains all functionality and properties
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class TemplateItem(BaseModel):
    """
    Template Item Model
    Maintains all properties and functionality
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str  # "greeting", "reminder", "notification"
    title: str
    message: str
    variables: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    def personalize_message(self, user_name: str, **kwargs) -> str:
        """
        Personalize message with variables
        """
        result = self.message
        for variable in self.variables:
            placeholder = f"{{{variable}}}"
            if variable == "userName":
                result = result.replace(placeholder, user_name)
            elif variable in kwargs:
                result = result.replace(placeholder, str(kwargs[variable]))
        return result
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        """
        Convert to Firebase-compatible dictionary - Same structure as iOS
        """
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "variables": self.variables,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "TemplateItem":
        """
        Create TemplateItem instance from Firebase data - Same as iOS
        """
        def parse_datetime(dt_str: str) -> datetime:
            if not dt_str:
                return datetime.now()
            try:
                return datetime.fromisoformat(dt_str)
            except ValueError:
                return datetime.now()
        
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            type=data.get("type", "greeting"),
            title=data.get("title", ""),
            message=data.get("message", ""),
            variables=data.get("variables", []),
            created_at=parse_datetime(data.get("created_at", "")),
            updated_at=parse_datetime(data.get("updated_at", ""))
        )


class UserPreferences(BaseModel):
    """
    User Preferences Model - Exact conversion from iOS UserPreferences class
    Maintains all properties and functionality from iOS version
    """
    is_system_enabled: bool = True
    morning_notification_time: str = "10:00"
    evening_notification_time: str = "17:00"
    notification_frequency: str = "daily"  # "daily", "weekly", "custom"
    preferred_voice: str = "Kate"
    voice_speed: float = 1.0
    dark_mode: bool = False
    notifications_enabled: bool = True
    engagement_level: str = "medium"  # "low", "medium", "high"
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        """
        Convert to Firebase-compatible dictionary - Same structure as iOS
        """
        return {
            "is_system_enabled": self.is_system_enabled,
            "morning_notification_time": self.morning_notification_time,
            "evening_notification_time": self.evening_notification_time,
            "notification_frequency": self.notification_frequency,
            "preferred_voice": self.preferred_voice,
            "voice_speed": self.voice_speed,
            "dark_mode": self.dark_mode,
            "notifications_enabled": self.notifications_enabled,
            "engagement_level": self.engagement_level
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "UserPreferences":
        """
        Create UserPreferences instance from Firebase data - Same as iOS
        """
        return cls(
            is_system_enabled=data.get("is_system_enabled", True),
            morning_notification_time=data.get("morning_notification_time", "10:00"),
            evening_notification_time=data.get("evening_notification_time", "17:00"),
            notification_frequency=data.get("notification_frequency", "daily"),
            preferred_voice=data.get("preferred_voice", "Kate"),
            voice_speed=data.get("voice_speed", 1.0),
            dark_mode=data.get("dark_mode", False),
            notifications_enabled=data.get("notifications_enabled", True),
            engagement_level=data.get("engagement_level", "medium")
        )
    
    @classmethod
    def default(cls) -> "UserPreferences":
        """
        Get default user preferences - Same functionality as iOS
        """
        return cls()


class ExtractedEvent(BaseModel):
    """
    Extracted Event Model - Exact conversion from iOS ExtractedEvent class
    Maintains all properties and functionality from iOS version
    """
    title: str
    start_iso: str
    end_iso: Optional[str] = None
    timezone: str = "UTC"
    confidence: float = 0.0
    source_text: str
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        """
        Convert to Firebase-compatible dictionary - Same structure as iOS
        """
        return {
            "title": self.title,
            "start_iso": self.start_iso,
            "end_iso": self.end_iso,
            "timezone": self.timezone,
            "confidence": self.confidence,
            "source_text": self.source_text
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "ExtractedEvent":
        """
        Create ExtractedEvent instance from Firebase data - Same as iOS
        """
        return cls(
            title=data.get("title", ""),
            start_iso=data.get("start_iso", ""),
            end_iso=data.get("end_iso"),
            timezone=data.get("timezone", "UTC"),
            confidence=data.get("confidence", 0.0),
            source_text=data.get("source_text", "")
        )
