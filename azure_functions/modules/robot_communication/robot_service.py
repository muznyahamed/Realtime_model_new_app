"""
Robot Service - Robot communication functionality
Handles robot interactions, voice processing, and gesture recognition
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

from ..user_management.user_model import User, ChatMessage
from ..knowledge_system.knowledge_model import KnowledgeFile
from ..audio_system.audio_manager import AudioManager
# Firebase module removed - using Cosmos DB instead

logger = logging.getLogger(__name__)


class RobotService:
    """
    Robot Service - Robot communication class
    Handles robot interactions, voice processing, and gesture recognition
    """
    
    def __init__(self, cosmos_service=None):
        self.cosmos_service = cosmos_service
        self.audio_manager = AudioManager()
        self.connected_robots: Dict[str, Dict[str, Any]] = {}
    
    async def process_voice_interaction(
        self, 
        user_id: str, 
        robot_id: str, 
        voice_text: str,
        audio_data: Optional[bytes] = None
    ) -> Dict[str, Any]:
        """
        Process voice interaction from robot
        """
        try:
            logger.info(f"Processing voice interaction from robot {robot_id} for user {user_id}")
            
            # Load user data
            user = await self.cosmos_service.get_user(user_id) if self.cosmos_service else None
            if not user:
                return {"error": "User not found"}
            
            # Load knowledge file
            from ..knowledge_system.knowledge_manager import KnowledgeManager
            knowledge_manager = KnowledgeManager(self.cosmos_service)
            knowledge_file = await knowledge_manager.load_knowledge_file(user_id)
            
            # Add user message to chat history
            user.add_chat_message("user", voice_text)
            
            # Process with AI
            response_text = ""
            response_audio = None
            
            def on_text_chunk(chunk: str):
                nonlocal response_text
                response_text += chunk
            
            def on_audio_chunk(chunk: bytes):
                nonlocal response_audio
                if response_audio is None:
                    response_audio = chunk
                else:
                    response_audio += chunk
            
            def on_complete(final_text: str):
                pass
            
            await self.audio_manager.streaming_chat_with_tts(
                [{"role": "user", "content": voice_text}],
                knowledge_file,
                user.memories,
                on_text_chunk,
                on_audio_chunk,
                on_complete
            )
            
            # Add assistant response to chat history
            user.add_chat_message("assistant", response_text)
            
            # Save updated user data
            if self.cosmos_service:
                await self.cosmos_service.update_user(user_id, user.to_dict())
            
            # Process end of conversation
            await knowledge_manager.process_end_of_conversation(user_id, user.chat_history)
            
            return {
                "response": {
                    "text": response_text,
                    "audio_data": response_audio.hex() if response_audio else None
                },
                "robot_id": robot_id,
                "user_id": user_id,
                "timestamp": user.chat_history[-1].timestamp.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in voice interaction: {e}")
            return {"error": str(e)}
    
    async def process_gesture_interaction(
        self, 
        user_id: str, 
        robot_id: str, 
        gesture_type: str,
        gesture_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process gesture interaction from robot
        """
        try:
            logger.info(f"Processing gesture interaction: {gesture_type} from robot {robot_id}")
            
            # Process gesture based on type
            response = await self._process_gesture(user_id, gesture_type, gesture_data)
            
            return {
                "gesture_response": response,
                "robot_id": robot_id,
                "user_id": user_id
            }
            
        except Exception as e:
            logger.error(f"Error in gesture interaction: {e}")
            return {"error": str(e)}
    
    async def process_status_update(
        self, 
        user_id: str, 
        robot_id: str, 
        status_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process robot status update
        """
        try:
            status = status_data.get("status")
            battery_level = status_data.get("battery_level")
            connection_status = status_data.get("connection_status")
            
            # Log robot status
            logger.info(f"Robot {robot_id} status update: {status}")
            
            # Store robot status
            robot_status = {
                "robot_id": robot_id,
                "user_id": user_id,
                "status": status,
                "battery_level": battery_level,
                "connection_status": connection_status,
                "timestamp": status_data.get("timestamp", datetime.now().isoformat())
            }
            
            # Update connected robots registry
            self.connected_robots[robot_id] = robot_status
            
            return {
                "message": "Robot status updated successfully",
                "robot_id": robot_id,
                "status": status
            }
            
        except Exception as e:
            logger.error(f"Error in status update: {e}")
            return {"error": str(e)}
    
    async def get_robot_status(self, user_id: str, robot_id: str) -> Dict[str, Any]:
        """
        Get robot status and capabilities
        """
        try:
            # Get robot capabilities and status
            robot_info = {
                "robot_id": robot_id,
                "user_id": user_id,
                "capabilities": {
                    "voice": True,
                    "gestures": True,
                    "facial_expressions": True,
                    "movement": True
                },
                "status": "active",
                "battery_level": 85,
                "connection_status": "connected"
            }
            
            # Update with real status if available
            if robot_id in self.connected_robots:
                robot_info.update(self.connected_robots[robot_id])
            
            return robot_info
            
        except Exception as e:
            logger.error(f"Error getting robot status: {e}")
            return {"error": str(e)}
    
    async def _process_gesture(self, user_id: str, gesture_type: str, gesture_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process robot gesture
        """
        try:
            # Process different gesture types
            if gesture_type == "wave":
                return {
                    "response": "Hello! How can I help you today?",
                    "action": "wave_back"
                }
            elif gesture_type == "nod":
                return {
                    "response": "I understand. Let me help you with that.",
                    "action": "nod_acknowledge"
                }
            elif gesture_type == "point":
                return {
                    "response": "I see what you're pointing at.",
                    "action": "look_at_point"
                }
            else:
                return {
                    "response": "I see your gesture.",
                    "action": "acknowledge"
                }
                
        except Exception as e:
            logger.error(f"Error processing gesture: {e}")
            return {
                "response": "I didn't understand that gesture.",
                "action": "confused"
            }
    
    async def simulate_robot_interaction(
        self, 
        user_id: str, 
        simulation_type: str = "voice"
    ) -> Dict[str, Any]:
        """
        Simulate robot interaction for testing
        """
        try:
            logger.info(f"Simulating {simulation_type} interaction for user {user_id}")
            
            # Simulate different types of interactions
            if simulation_type == "voice":
                simulation_data = {
                    "type": "voice",
                    "data": {
                        "text": "Hello, how are you today?",
                        "audio_data": None
                    }
                }
            elif simulation_type == "gesture":
                simulation_data = {
                    "type": "gesture",
                    "data": {
                        "gesture_type": "wave",
                        "gesture_data": {"intensity": 0.8}
                    }
                }
            elif simulation_type == "status":
                simulation_data = {
                    "type": "status",
                    "data": {
                        "status": "active",
                        "battery_level": 75,
                        "connection_status": "connected"
                    }
                }
            else:
                return {"error": f"Unknown simulation type: {simulation_type}"}
            
            # Process the simulation
            if simulation_type == "voice":
                return await self.process_voice_interaction(
                    user_id, 
                    "simulated_robot", 
                    simulation_data["data"]["text"],
                    simulation_data["data"]["audio_data"]
                )
            elif simulation_type == "gesture":
                return await self.process_gesture_interaction(
                    user_id, 
                    "simulated_robot", 
                    simulation_data["data"]["gesture_type"],
                    simulation_data["data"]["gesture_data"]
                )
            elif simulation_type == "status":
                return await self.process_status_update(
                    user_id, 
                    "simulated_robot", 
                    simulation_data["data"]
                )
            
        except Exception as e:
            logger.error(f"Error in robot simulation: {e}")
            return {"error": str(e)}
    
    def get_connected_robots(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get connected robots for user
        """
        try:
            user_robots = [
                robot_info for robot_info in self.connected_robots.values()
                if robot_info.get("user_id") == user_id
            ]
            return user_robots
            
        except Exception as e:
            logger.error(f"Error getting connected robots: {e}")
            return []
    
    def disconnect_robot(self, robot_id: str) -> bool:
        """
        Disconnect robot
        """
        try:
            if robot_id in self.connected_robots:
                del self.connected_robots[robot_id]
                logger.info(f"Robot {robot_id} disconnected")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Error disconnecting robot: {e}")
            return False
