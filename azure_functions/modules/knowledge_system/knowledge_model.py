from typing import Dict, List, Any, Optional, ClassVar
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class Memory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    category: Optional[str] = None
    importance: float = 0.5
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "category": self.category,
            "importance": self.importance
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "Memory":
        timestamp = datetime.now()
        if data.get("timestamp"):
            try:
                timestamp = datetime.fromisoformat(data["timestamp"])
            except ValueError:
                pass
        
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data.get("content", ""),
            timestamp=timestamp,
            category=data.get("category"),
            importance=data.get("importance", 0.5)
        )


class KnowledgeFile(BaseModel):
    personal: str = ""
    personal_last_updated: datetime = Field(default_factory=datetime.now)
    family: str = ""
    family_last_updated: datetime = Field(default_factory=datetime.now)
    health: str = ""
    health_last_updated: datetime = Field(default_factory=datetime.now)
    activities: str = ""
    activities_last_updated: datetime = Field(default_factory=datetime.now)
    events: str = ""
    events_last_updated: datetime = Field(default_factory=datetime.now)
    today: str = ""
    today_last_updated: datetime = Field(default_factory=datetime.now)
    emotional: str = ""
    emotional_last_updated: datetime = Field(default_factory=datetime.now)
    communication: str = ""
    communication_last_updated: datetime = Field(default_factory=datetime.now)
    current_concerns: str = ""
    current_concerns_last_updated: datetime = Field(default_factory=datetime.now)
    
    CATEGORY_DISPLAY_NAMES: ClassVar[List[tuple]] = [
        ("personal", "Personality:"),
        ("communication", "Preferences:"),
        ("activities", "Activities:"),
        ("events", "Events:"),
        ("today", "Today:"),
        ("family", "Family:"),
        ("health", "Health:"),
        ("emotional", "Emotional:"),
        ("current_concerns", "Current Concerns:")
    ]
    
    def get_content(self, category: str) -> str:
        category_map = {
            "personal": self.personal,
            "family": self.family,
            "health": self.health,
            "activities": self.activities,
            "events": self.events,
            "today": self.today,
            "emotional": self.emotional,
            "communication": self.communication,
            "current_concerns": self.current_concerns
        }
        return category_map.get(category, "")
    
    def set_content(self, content: str, category: str) -> None:
        now = datetime.now()
        category_map = {
            "personal": ("personal", "personal_last_updated"),
            "family": ("family", "family_last_updated"),
            "health": ("health", "health_last_updated"),
            "activities": ("activities", "activities_last_updated"),
            "events": ("events", "events_last_updated"),
            "today": ("today", "today_last_updated"),
            "emotional": ("emotional", "emotional_last_updated"),
            "communication": ("communication", "communication_last_updated"),
            "current_concerns": ("current_concerns", "current_concerns_last_updated")
        }
        
        if category in category_map:
            field_name, timestamp_field = category_map[category]
            setattr(self, field_name, content)
            setattr(self, timestamp_field, now)
    
    def is_empty(self) -> bool:
        categories = [
            self.personal, self.family, self.health, self.activities,
            self.events, self.today, self.emotional, self.communication,
            self.current_concerns
        ]
        return all(not category.strip() for category in categories)
    
    def get_non_empty_category_count(self) -> int:
        categories = [
            self.personal, self.family, self.health, self.activities,
            self.events, self.today, self.emotional, self.communication,
            self.current_concerns
        ]
        return sum(1 for category in categories if category.strip())
    
    def to_text_format(self) -> str:
        if self.is_empty():
            return "No user information available yet."
        
        text_content = ""
        for key, display in self.CATEGORY_DISPLAY_NAMES:
            value = self.get_content(key)
            if value.strip():
                text_content += f"{display}\n\n{value}\n\n"
        
        return text_content.strip()
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        return {
            "personal": self.personal,
            "personal_last_updated": self.personal_last_updated.isoformat(),
            "family": self.family,
            "family_last_updated": self.family_last_updated.isoformat(),
            "health": self.health,
            "health_last_updated": self.health_last_updated.isoformat(),
            "activities": self.activities,
            "activities_last_updated": self.activities_last_updated.isoformat(),
            "events": self.events,
            "events_last_updated": self.events_last_updated.isoformat(),
            "today": self.today,
            "today_last_updated": self.today_last_updated.isoformat(),
            "emotional": self.emotional,
            "emotional_last_updated": self.emotional_last_updated.isoformat(),
            "communication": self.communication,
            "communication_last_updated": self.communication_last_updated.isoformat(),
            "current_concerns": self.current_concerns,
            "current_concerns_last_updated": self.current_concerns_last_updated.isoformat()
        }
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "KnowledgeFile":
        def parse_datetime(date_str: str) -> datetime:
            if not date_str:
                return datetime.now()
            try:
                return datetime.fromisoformat(date_str)
            except ValueError:
                return datetime.now()
        
        return cls(
            personal=data.get("personal", ""),
            personal_last_updated=parse_datetime(data.get("personal_last_updated", "")),
            family=data.get("family", ""),
            family_last_updated=parse_datetime(data.get("family_last_updated", "")),
            health=data.get("health", ""),
            health_last_updated=parse_datetime(data.get("health_last_updated", "")),
            activities=data.get("activities", ""),
            activities_last_updated=parse_datetime(data.get("activities_last_updated", "")),
            events=data.get("events", ""),
            events_last_updated=parse_datetime(data.get("events_last_updated", "")),
            today=data.get("today", ""),
            today_last_updated=parse_datetime(data.get("today_last_updated", "")),
            emotional=data.get("emotional", ""),
            emotional_last_updated=parse_datetime(data.get("emotional_last_updated", "")),
            communication=data.get("communication", ""),
            communication_last_updated=parse_datetime(data.get("communication_last_updated", "")),
            current_concerns=data.get("current_concerns", ""),
            current_concerns_last_updated=parse_datetime(data.get("current_concerns_last_updated", ""))
        )
