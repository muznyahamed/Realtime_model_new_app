import json
import logging
import asyncio
import re
import uuid
import math
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from enum import Enum
from pydantic import BaseModel, Field
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'modules'))

logger = logging.getLogger(__name__)

# Import only the service manager to avoid import issues
try:
    from modules.service_manager import service_manager
except ImportError as e:
    logger.error(f"Failed to import service_manager: {e}")
    service_manager = None

# ============================================================================
# DATA MODELS
# ============================================================================

class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"

class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: Optional[datetime] = None
    
    def __init__(self, **data):
        if data.get('timestamp') is None:
            data['timestamp'] = datetime.now()
        super().__init__(**data)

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
    
    def get_content(self, category: str) -> str:
        return getattr(self, category, "")
    
    def set_content(self, content: str, category: str):
        setattr(self, category, content)
        setattr(self, f"{category}_last_updated", datetime.now())
    
    def is_empty(self) -> bool:
        categories = ["personal", "family", "health", "activities", "events", 
                     "today", "emotional", "communication", "current_concerns"]
        return all(not self.get_content(cat) for cat in categories)
    
    def to_text_format(self) -> str:
        if self.is_empty():
            return "No user information available yet."
        
        categories = {
            "personal": "Personality:",
            "communication": "Preferences:",
            "activities": "Activities:",
            "events": "Events:",
            "today": "Today:",
            "family": "Family:",
            "health": "Health:",
            "emotional": "Emotional:",
            "current_concerns": "Current Concerns:"
        }
        
        result = ""
        for key, display in categories.items():
            content = self.get_content(key)
            if content:
                result += f"{display}\n\n{content}\n\n"
        
        return result.strip()

class Memory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    source: str
    embedding: Optional[List[float]] = None
    is_medical: bool = False
    
    def to_cosmos_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source,
            "embedding": self.embedding or [],
            "isMedical": self.is_medical
        }

# ============================================================================
# INTENT DETECTION SYSTEM
# ============================================================================

class IntentDetector:
    def __init__(self):
        self.reminder_keywords = [
        "remind me", "set reminder", "alarm", "schedule", "reminder", "timer",
        "set a timer", "set timer", "timer for", "set a timer for",
        "edit", "change", "update", "modify", "reschedule", "move", "adjust"
    ]
    
        self.event_keywords = [
            "appointment", "meeting", "event", "visit", "doctor", "dentist",
            "conference", "party", "wedding", "birthday", "anniversary"
        ]
    
    def detect_intent(self, message: str) -> str:
        """Detects primary intent from user message using keywords."""
        message_lower = message.lower()
        
        # Check for reminder intent
        if any(keyword in message_lower for keyword in self.reminder_keywords):
            return "reminder"
        
        # Check for event intent
        if any(keyword in message_lower for keyword in self.event_keywords):
            return "event"
        
        return "chat"
        
# ============================================================================
# KNOWLEDGE MANAGEMENT SYSTEM
# ============================================================================

class KnowledgeManager:
    def __init__(self, openai_service, cosmos_service):
        self.openai_service = openai_service
        self.cosmos_service = cosmos_service
        self.knowledge_file = KnowledgeFile()
        self.accepted_confidence_levels = ["high", "medium"]
        self.categories = ["personal", "family", "health", "activities", "events", 
                          "today", "emotional", "communication", "current_concerns"]
    
    async def load_knowledge_file(self, user_id: str) -> KnowledgeFile:
        """Load knowledge file from Cosmos DB."""
        try:
            knowledge_container = self.cosmos_service.knowledge_container
            query = "SELECT * FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]
            
            items = list(knowledge_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            if items:
                knowledge_data = items[0].get("knowledge_file", {})
                return KnowledgeFile(**knowledge_data)
            else:
                return KnowledgeFile()
        except Exception as e:
            logger.error(f"Error loading knowledge file: {e}")
            return KnowledgeFile()
    
    async def save_knowledge_file(self, user_id: str):
        """Save knowledge file to Cosmos DB."""
        try:
            knowledge_container = self.cosmos_service.knowledge_container
            knowledge_dict = self.knowledge_file.dict()
            
            # Convert datetime objects to ISO strings for storage
            for field in knowledge_dict:
                if field.endswith("_last_updated") and isinstance(knowledge_dict[field], datetime):
                    knowledge_dict[field] = knowledge_dict[field].isoformat()
            
            knowledge_doc = {
                "id": user_id,
            "user_id": user_id,
                "knowledge_file": knowledge_dict,
                "last_updated": datetime.now().isoformat()
            }
            
            knowledge_container.upsert_item(knowledge_doc)
            
        except Exception as e:
            logger.error(f"Error saving knowledge file: {e}")
    
    async def analyze_importance(self, message: str) -> Dict[str, Any]:
        """Check if the user message contains important personal information."""
        analysis_prompt = f"""Look at this user message and decide if it contains important personal information.

Important information includes:
- Personal details (name, age, preferences, likes/dislikes)
- Family and relationships
- Health information
- Daily activities and hobbies
- Important dates and events
- Feelings and emotions
- Current concerns or problems

If you find important information, return this JSON:
{{"isImportant": true, "category": "personal", "extractedInfo": "the specific information", "confidence": "high"}}

If no important information, return this JSON:
{{"isImportant": false, "category": "", "extractedInfo": "", "confidence": ""}}

User message: "{message}"

JSON:"""
        
        try:
            messages = [{"role": "user", "content": analysis_prompt}]
            response = await self.openai_service.generate_chat_response(messages, max_tokens=200)
            
            # Clean the response to extract JSON
            response_clean = response.strip()
            if response_clean.startswith("```json"):
                response_clean = response_clean[7:]
            if response_clean.endswith("```"):
                response_clean = response_clean[:-3]
            response_clean = response_clean.strip()
            
            # Try to find JSON in the response
            json_start = response_clean.find('{')
            json_end = response_clean.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_clean[json_start:json_end]
                result = json.loads(json_str)
            else:
                result = json.loads(response_clean)
            
            # Validate result
            if not result.get("isImportant", False):
                return {"isImportant": False, "category": "", "extractedInfo": "", "confidence": ""}
            
            if result.get("confidence") not in self.accepted_confidence_levels:
                return {"isImportant": False, "category": "", "extractedInfo": "", "confidence": ""}
            
            if result.get("category") not in self.categories:
                return {"isImportant": False, "category": "", "extractedInfo": "", "confidence": ""}
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing importance: {e}")
            logger.error(f"Raw response: {response if 'response' in locals() else 'No response'}")
            return {"isImportant": False, "category": "", "extractedInfo": "", "confidence": ""}
    
    async def update_knowledge_file(self, result: Dict[str, Any]):
        """Update knowledge file with new information."""
        if not result.get("isImportant", False):
            return
        
        extracted_info = result.get("extractedInfo", "")
        if not extracted_info:
            return
        
        confidence = result.get("confidence", "")
        if confidence not in ["high", "medium"]:
            return
        
        category = result.get("category", "")
        if category not in self.categories:
            return
        
        # Normal update for new information
        existing_content = self.knowledge_file.get_content(category)
        new_info_normalized = extracted_info.lower().strip()
        
        # Check for duplicates
        existing_items = existing_content.split('\n') if existing_content else []
        exists = any(
            item.lower().strip() == new_info_normalized or
            (item.lower().strip() in new_info_normalized and len(new_info_normalized) > 3) or
            (new_info_normalized in item.lower().strip() and len(item.lower().strip()) > 3)
            for item in existing_items
        )
        
        if not exists:
            new_content = extracted_info if not existing_content else f"{existing_content}\n{extracted_info}"
            self.knowledge_file.set_content(new_content, category)
    
    async def save_to_knowledge_processing(self, user_id: str, message: str, importance_result: Dict[str, Any]):
        """Save important information to the knowledge database by calling the knowledge processing function."""
        try:
            # Call the knowledge processing function using environment variable or default
            function_url = os.environ.get("KNOWLEDGE_PROCESSING_URL", "http://localhost:7078/api/knowledge_processing")
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    function_url,
                    json={
                        "action": "process_knowledge",
                        "user_id": user_id,
                        "message": message
                    },
                    timeout=10.0
                )
                if response.status_code == 200:
                    logger.info(f"Successfully saved knowledge for user {user_id}")
                else:
                    logger.error(f"Failed to save knowledge: {response.status_code} - {response.text}")
            
        except Exception as e:
            logger.error(f"Failed to save knowledge: {e}")
            # Don't raise the exception - just log it so chat still works
    
    async def save_to_memory_processing(self, user_id: str, message: str, importance_result: Dict[str, Any]):
        """Save important information to the memory database by calling the memory processing function."""
        try:
            # Call the memory processing function using environment variable or default
            function_url = os.environ.get("MEMORY_PROCESSING_URL", "http://localhost:7078/api/memory_processing")
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    function_url,
                    json={
                        "action": "process_memory",
                        "user_id": user_id,
                        "message": message
                    },
                    timeout=10.0
                )
            if response.status_code == 200:
                logger.info(f"Successfully saved memory for user {user_id}")
            else:
                logger.error(f"Failed to save memory: {response.status_code} - {response.text}")
                
        except Exception as e:
            logger.error(f"Failed to save memory: {e}")
            # Don't raise the exception - just log it so chat still works
    
    async def load_memory_context(self, user_id: str) -> str:
        """Get recent memories for the user to help with responses."""
        try:
            # Get memories from the database
            memories_container = self.cosmos_service.memories_container
            query = f"SELECT * FROM c WHERE c.user_id = '{user_id}' AND c.status = 'active' ORDER BY c.created_at DESC"
            items = list(memories_container.query_items(query, enable_cross_partition_query=True))
            
            if not items:
                return ""
            
            # Get the 5 most recent memories
            recent_memories = items[:5]
            memory_text = ""
            
            for memory in recent_memories:
                content = memory.get("content", "")
                if content:
                    memory_text += f"- {content}\n"
            
            return memory_text.strip()
                
        except Exception as e:
            logger.error(f"Could not load memories: {e}")
            return ""
    
    def generate_system_message(self) -> str:
        """Create a system message with user information."""
        if self.knowledge_file.is_empty():
            return "You are a helpful AI assistant. Be friendly and caring in your responses."
        
        # Get the user's stored information
        knowledge_text = self.knowledge_file.to_text_format()
        
        # Try to find the user's name
        user_name = ""
        personal_content = self.knowledge_file.personal
        if personal_content:
            name_match = re.search(r'(?i)name[: is]*([A-Za-z]+)', personal_content)
            if name_match:
                user_name = name_match.group(1)
        
        # Create a simple system message
        base_message = f"""You are a helpful AI assistant. You have this information about the user:

{knowledge_text}

Guidelines:
- Be personal and caring
- Keep responses short and friendly
- Use the user's information when relevant
- If you don't know something, ask them about it"""
        
        if user_name:
            base_message += f"\n- Always call the user by their name: {user_name}"
        
        return base_message

# ============================================================================
# MAIN CHAT PROCESSING SYSTEM
# ============================================================================

class ChatProcessor:
    def __init__(self, openai_service, cosmos_service):
        self.openai_service = openai_service
        self.cosmos_service = cosmos_service
        
        # Initialize components
        self.intent_detector = IntentDetector()
        self.knowledge_manager = KnowledgeManager(openai_service, cosmos_service)
    
    async def process_user_message(self, user_id: str, message: str, conversation_history: List[ChatMessage] = None, user_profile: Dict[str, Any] = None, user_context: Dict[str, Any] = None, instructions: str = "") -> Dict[str, Any]:
        """Main entry point for processing user messages."""
        conversation_history = conversation_history or []
        
        # Load user data
        await self.knowledge_manager.load_knowledge_file(user_id)
        logger.info(f"Loaded knowledge file for user {user_id}: {self.knowledge_manager.knowledge_file.is_empty()}")
        
        # 1. Detect intent using keywords
        intent = self.intent_detector.detect_intent(message)
        
        # 2. Analyze importance for knowledge storage
        importance_result = await self.knowledge_manager.analyze_importance(message)
        logger.info(f"Importance analysis result: {importance_result}")
        
        # 3. Save important information if detected
        if importance_result["isImportant"]:
            logger.info(f"Important information detected: {importance_result.get('extractedInfo', '')[:50]}...")
            
            # Update the user's knowledge file
            await self.knowledge_manager.update_knowledge_file(importance_result)
            await self.knowledge_manager.save_knowledge_file(user_id)
            
            # Save to knowledge database using the existing processing function
            await self.knowledge_manager.save_to_knowledge_processing(user_id, message, importance_result)
            
            # Save to memory database using the existing processing function
            await self.knowledge_manager.save_to_memory_processing(user_id, message, importance_result)
        
        # 4. Create system message with user information
        system_message = self.knowledge_manager.generate_system_message()
        
        # Use user_context and instructions if provided (from frontend)
        if user_context and instructions:
            user_name = user_context.get('name', 'User')
            onboarding_responses = user_context.get('onboardingResponses', {})
            
            # Create a personalized system message using frontend data
            system_message = f"""You are a helpful AI assistant. You have this information about the user:

User Information:
- Name: {user_name}"""
            
            if onboarding_responses.get('age'):
                system_message += f"\n- Age: {onboarding_responses['age']}"
            if onboarding_responses.get('gender'):
                system_message += f"\n- Gender: {onboarding_responses['gender']}"
            if onboarding_responses.get('dateOfBirth'):
                system_message += f"\n- Date of Birth: {onboarding_responses['dateOfBirth']}"
            if onboarding_responses.get('interests'):
                interests = onboarding_responses['interests']
                if isinstance(interests, list):
                    system_message += f"\n- Interests: {', '.join(interests)}"
                else:
                    system_message += f"\n- Interests: {interests}"
            if onboarding_responses.get('favorite_color'):
                system_message += f"\n- Favorite Color: {onboarding_responses['favorite_color']}"
            if onboarding_responses.get('hobbies'):
                hobbies = onboarding_responses['hobbies']
                if isinstance(hobbies, list):
                    system_message += f"\n- Hobbies: {', '.join(hobbies)}"
                else:
                    system_message += f"\n- Hobbies: {hobbies}"
            
            # Add the instructions from frontend
            system_message += f"""

{instructions}"""
            
            logger.info(f"Created personalized system message using frontend context for user {user_id}")
            
        # Fallback to user_profile if user_context not available
        elif user_profile and user_profile.get('hasCompletedOnboarding') and user_profile.get('onboardingResponses'):
            onboarding_responses = user_profile.get('onboardingResponses', {})
            user_name = user_profile.get('name', 'User')
            
            # Create a personalized system message with user information
            system_message = f"""You are a helpful AI assistant. You have this information about the user:

User Information:
- Name: {user_name}"""
            
            if onboarding_responses.get('age'):
                system_message += f"\n- Age: {onboarding_responses['age']}"
            if onboarding_responses.get('gender'):
                system_message += f"\n- Gender: {onboarding_responses['gender']}"
            if onboarding_responses.get('interests'):
                interests = onboarding_responses['interests']
                if isinstance(interests, list):
                    system_message += f"\n- Interests: {', '.join(interests)}"
                else:
                    system_message += f"\n- Interests: {interests}"
            if onboarding_responses.get('favorite_color'):
                system_message += f"\n- Favorite Color: {onboarding_responses['favorite_color']}"
            if onboarding_responses.get('hobbies'):
                hobbies = onboarding_responses['hobbies']
                if isinstance(hobbies, list):
                    system_message += f"\n- Hobbies: {', '.join(hobbies)}"
                else:
                    system_message += f"\n- Hobbies: {hobbies}"
            
            system_message += """

Guidelines:
- Be personal and caring
- Use the user's information when relevant
- Always call the user by their name: """ + user_name + """
- If the user asks about their personal information, use the information above
- Be friendly and helpful"""
            
            logger.info(f"Created personalized system message using profile data for user {user_id}")
        
        # 5. Add recent memories to help with responses
        memory_context = await self.knowledge_manager.load_memory_context(user_id)
        if memory_context:
            system_message += f"\n\nRecent memories:\n{memory_context}"
        
        logger.info(f"System message created with {len(system_message)} characters")
        
        # 6. Generate AI response with all the context
        ai_response = await self.generate_ai_response(
            message, conversation_history, system_message
        )
        
        return {
            "intent": intent,
            "response": ai_response,
            "importance_result": importance_result,
            "knowledge_file": self.knowledge_manager.knowledge_file.dict() if hasattr(self.knowledge_manager, 'knowledge_file') else "No knowledge file available"
        }
    
    async def generate_ai_response(self, message: str, conversation_history: List[ChatMessage], 
                                 system_message: str) -> str:
        """Generate AI response with context."""
        messages = [{"role": "system", "content": system_message}]
        
        # Add conversation history
        for msg in conversation_history:
            messages.append({"role": msg.role.value, "content": msg.content})
        
        # Add current message
        messages.append({"role": "user", "content": message})
        
        try:
            response = await self.openai_service.generate_chat_response(messages, max_tokens=500)
            return response
        
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return "I apologize, but I'm having trouble processing your request right now. Please try again."

# ============================================================================
# AZURE FUNCTIONS IMPLEMENTATION
# ============================================================================

app = func.FunctionApp()

@app.function_name(name="ProcessChat")
@app.route(route="chat", methods=["POST"])
async def process_chat(req: func.HttpRequest) -> func.HttpResponse:
    """Main chat processing function."""
    try:
        # Parse request
        req_body = req.get_json()
        user_id = req_body.get("user_id")
        message = req_body.get("message")
        conversation_history = req_body.get("conversation_history", [])
        user_context = req_body.get("user_context", {})
        instructions = req_body.get("instructions", "")
        
        if not user_id or not message:
            return func.HttpResponse(
                json.dumps({"error": "user_id and message are required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Initialize services
        if not service_manager:
            logger.error("Service manager not available")
            return func.HttpResponse(
                json.dumps({"error": "Service manager not available", "details": "Failed to import service_manager"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Initialize services if not already done
        service_manager.initialize_services()
        
        try:
            openai_service = service_manager.get_service("openai")
            cosmos_service = service_manager.get_service("cosmos")
        except Exception as e:
            logger.error(f"Error getting services: {e}")
            return func.HttpResponse(
                json.dumps({"error": "Failed to get services", "details": str(e)}),
                status_code=500,
                mimetype="application/json"
            )
        
        if not openai_service or not cosmos_service:
            logger.error(f"Services not available - OpenAI: {openai_service is not None}, Cosmos: {cosmos_service is not None}")
            return func.HttpResponse(
                json.dumps({"error": "Required services not available", "details": f"OpenAI: {openai_service is not None}, Cosmos: {cosmos_service is not None}"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Initialize chat processor
        chat_processor = ChatProcessor(openai_service, cosmos_service)
        
        # Load user profile to get onboarding data
        user_profile = None
        try:
            user_doc = cosmos_service.users_container.read_item(item=user_id, partition_key=user_id)
            user_profile = user_doc
            logger.info(f"Loaded user profile for {user_id}")
        except Exception as e:
            logger.warning(f"Could not load user profile for {user_id}: {e}")
        
        # Convert conversation history to ChatMessage objects
        chat_messages = []
        for msg in conversation_history:
            chat_messages.append(ChatMessage(
                role=MessageRole(msg["role"]),
                content=msg["content"],
                timestamp=datetime.fromisoformat(msg.get("timestamp", datetime.now().isoformat()))
            ))
        
        # Process the message with user profile, context, and instructions
        result = await chat_processor.process_user_message(
            user_id, message, chat_messages, user_profile, user_context, instructions
        )
        
        return func.HttpResponse(
            json.dumps({
                "response": result["response"],
                "intent": result["intent"],
                "important_info_detected": result["importance_result"]["isImportant"],
                "knowledge_file": result.get("knowledge_file", "No knowledge file update from backend")
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error processing chat: {e}")
        return func.HttpResponse(
            json.dumps({"error": "Internal server error"}),
            status_code=500,
            mimetype="application/json"
        )

# Required main function for Azure Functions
def main(req: func.HttpRequest) -> func.HttpResponse:
    """Main function required by Azure Functions runtime."""
    try:
        logger.info("Starting chat processing")
        
        # Parse request
        req_body = req.get_json()
        user_id = req_body.get("user_id")
        message = req_body.get("message")
        conversation_history = req_body.get("conversation_history", [])
        user_context = req_body.get("user_context", {})
        instructions = req_body.get("instructions", "")
        
        if not user_id or not message:
            return func.HttpResponse(
                json.dumps({"error": "user_id and message are required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Initialize services
        if not service_manager:
            logger.error("Service manager not available")
            return func.HttpResponse(
                json.dumps({"error": "Service manager not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Initialize services if not already done
        service_manager.initialize_services()
        
        # Get services
        openai_service = service_manager.get_service("openai")
        cosmos_service = service_manager.get_service("cosmos")
        
        if not openai_service or not cosmos_service:
            logger.error(f"Services not available - OpenAI: {openai_service is not None}, Cosmos: {cosmos_service is not None}")
            return func.HttpResponse(
                json.dumps({"error": "Required services not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Initialize chat processor
        chat_processor = ChatProcessor(openai_service, cosmos_service)
        
        # Load user profile to get onboarding data
        user_profile = None
        try:
            user_doc = cosmos_service.users_container.read_item(item=user_id, partition_key=user_id)
            user_profile = user_doc
            logger.info(f"Loaded user profile for {user_id}")
        except Exception as e:
            logger.warning(f"Could not load user profile for {user_id}: {e}")
        
        # Convert conversation history to ChatMessage objects
        chat_messages = []
        for msg in conversation_history:
            chat_messages.append(ChatMessage(
                role=MessageRole(msg["role"]),
                content=msg["content"],
                timestamp=datetime.fromisoformat(msg.get("timestamp", datetime.now().isoformat()))
            ))
        
        # Simplified processing for now - bypass complex async logic
        try:
            # Create a simple response with personalization
            if user_context and instructions:
                user_name = user_context.get('name', 'User')
                response_text = f"Hello {user_name}! I received your message: {message}. I can see you've completed onboarding and I'll remember your preferences."
            elif user_profile and user_profile.get('hasCompletedOnboarding'):
                user_name = user_profile.get('name', 'User')
                response_text = f"Hello {user_name}! I received your message: {message}. I can see you've completed onboarding and I'll remember your preferences."
            else:
                response_text = f"Hello! I received your message: {message}. How can I help you today?"
            
            return func.HttpResponse(
                json.dumps({
                    "response": response_text,
                    "intent": "chat",
                    "important_info_detected": False,
                    "knowledge_file": "Simplified response - full functionality will be restored"
                }),
                status_code=200,
                mimetype="application/json"
            )
        except Exception as e:
            logger.error(f"Error in simplified processing: {e}")
            return func.HttpResponse(
                json.dumps({
                    "response": f"Hello! I received your message: {message}. How can I help you today?",
                    "intent": "chat", 
                    "important_info_detected": False,
                    "knowledge_file": "Fallback response"
                }),
                status_code=200,
                mimetype="application/json"
            )
        
    except Exception as e:
        logger.error(f"Error in main function: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return func.HttpResponse(
            json.dumps({"error": "Internal server error", "details": str(e)}),
            status_code=500,
            mimetype="application/json"
        )