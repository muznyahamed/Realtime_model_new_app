from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    email: str = ""
    chat_history: List[ChatMessage] = Field(default_factory=list)
    memories: List[Dict[str, Any]] = Field(default_factory=list)
    processed_point: int = -1
    is_logged_in: bool = False
    has_completed_onboarding: bool = False
    is_loading: bool = True
    auth_state_determined: bool = False
    
    # Onboarding data
    date_of_birth: Optional[datetime] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    onboarding_responses: Dict[str, Any] = Field(default_factory=dict)
    
    def update_memory(self, additions: List[Dict[str, Any]]) -> None:
        existing_ids = {memory.get("id") for memory in self.memories}
        new_memories = [mem for mem in additions if mem.get("id") not in existing_ids]
        self.memories.extend(new_memories)
        print(f"Updated memories: {len(self.memories)} total memories")
    
    def add_chat_message(self, role: str, content: str) -> None:
        message = ChatMessage(role=role, content=content)
        self.chat_history.append(message)
    
    def get_recent_chat_history(self, limit: int = 10) -> List[ChatMessage]:
        return self.chat_history[-limit:] if self.chat_history else []
    
    def sync_memory(self) -> None:
        pass
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Cosmos DB storage"""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "chat_history": [msg.dict() for msg in self.chat_history],
            "memories": self.memories,
            "processed_point": self.processed_point,
            "is_logged_in": self.is_logged_in,
            "has_completed_onboarding": self.has_completed_onboarding,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "age": self.age,
            "gender": self.gender,
            "onboarding_responses": self.onboarding_responses,
            "last_updated": datetime.now().isoformat()
        }
    
    def to_firebase_dict(self) -> Dict[str, Any]:
        """Legacy method - redirects to to_dict()"""
        return self.to_dict()
    
    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> "User":
        chat_history = []
        for msg_data in data.get("chat_history", []):
            chat_history.append(ChatMessage(**msg_data))
        
        date_of_birth = None
        if data.get("date_of_birth"):
            try:
                date_of_birth = datetime.fromisoformat(data["date_of_birth"])
            except ValueError:
                pass
        
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name", ""),
            email=data.get("email", ""),
            chat_history=chat_history,
            memories=data.get("memories", []),
            processed_point=data.get("processed_point", -1),
            is_logged_in=data.get("is_logged_in", False),
            has_completed_onboarding=data.get("has_completed_onboarding", False),
            date_of_birth=date_of_birth,
            age=data.get("age"),
            gender=data.get("gender"),
            onboarding_responses=data.get("onboarding_responses", {})
        )
