"""
Audio Manager - Audio processing and management functionality
Maintains audio state and provides TTS/STT capabilities
"""
import logging
import asyncio
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime

from .elevenlabs_service import ElevenLabsService

logger = logging.getLogger(__name__)


class AudioManager:
    """
    Audio Manager - Audio processing and management class
    Handles audio recording, playback, and TTS functionality
    """
    
    def __init__(self):
        self.elevenlabs_service = ElevenLabsService()
        self.is_processing_transcript = False
        self.is_audio_playing = False
        self.audio_queue: List[bytes] = []
        self.is_playing_from_queue = False
        self.is_recording = False
        self.transcript = ""
        self.is_assistant_processing = False
    
    @property
    def voice_speed(self) -> float:
        """
        Get voice speed for TTS playback
        """
        # Default speed setting
        return 0.9  # Default speed
    
    def clamp(self, value: float, min_val: float, max_val: float) -> float:
        """
        Clamp value between min and max values
        """
        if value < min_val:
            return min_val
        if value > max_val:
            return max_val
        return value
    
    async def start_listening(self) -> None:
        """
        Start audio recording/listening
        """
        try:
            if self.is_audio_playing:
                return
            
            if self.is_recording:
                return
            
            # Request speech recognition authorization
            logger.info("Starting audio listening")
            self.is_recording = True
            
        except Exception as e:
            logger.error(f"Failed to start listening: {e}")
            self.is_recording = False
    
    async def stop_listening(self) -> None:
        """
        Stop audio recording/listening
        """
        try:
            logger.info("Stopping audio listening")
            self.is_recording = False
            self.is_processing_transcript = False
            
        except Exception as e:
            logger.error(f"Failed to stop listening: {e}")
    
    async def process_audio_input(self, audio_data: bytes) -> str:
        """
        Process audio input for speech recognition
        """
        try:
            # Process speech recognition
            logger.info("Processing audio input")
            self.is_processing_transcript = True
            
            # Simulate processing time
            await asyncio.sleep(0.5)
            
            # Mock transcript result
            self.transcript = "Hello, this is a test transcript"
            self.is_processing_transcript = False
            
            return self.transcript
            
        except Exception as e:
            logger.error(f"Failed to process audio input: {e}")
            self.is_processing_transcript = False
            return ""
    
    async def play_audio(self, audio_data: bytes) -> None:
        """
        Play audio data
        """
        try:
            logger.info("Playing audio")
            self.is_audio_playing = True
            
            # Play audio data
            await asyncio.sleep(1.0)  # Simulate playback time
            
            self.is_audio_playing = False
            
        except Exception as e:
            logger.error(f"Failed to play audio: {e}")
            self.is_audio_playing = False
    
    async def queue_audio(self, audio_data: bytes) -> None:
        """
        Queue audio for playback
        """
        try:
            self.audio_queue.append(audio_data)
            logger.info(f"Audio queued. Queue length: {len(self.audio_queue)}")
            
            if not self.is_playing_from_queue:
                await self._process_audio_queue()
                
        except Exception as e:
            logger.error(f"Failed to queue audio: {e}")
    
    async def _process_audio_queue(self) -> None:
        """
        Process audio queue for playback
        """
        try:
            self.is_playing_from_queue = True
            
            while self.audio_queue:
                audio_data = self.audio_queue.pop(0)
                await self.play_audio(audio_data)
            
            self.is_playing_from_queue = False
            
        except Exception as e:
            logger.error(f"Failed to process audio queue: {e}")
            self.is_playing_from_queue = False
    
    async def clear_audio_queue(self) -> None:
        """
        Clear audio queue
        """
        try:
            self.audio_queue.clear()
            logger.info("Audio queue cleared")
            
        except Exception as e:
            logger.error(f"Failed to clear audio queue: {e}")
    
    async def process_text_to_speech(self, text: str, voice: str = "default") -> bytes:
        """
        Process text to speech conversion
        """
        try:
            logger.info(f"Processing TTS for text: {text[:50]}...")
            self.is_assistant_processing = True
            
            audio_data = await self.elevenlabs_service.tts_request(text, voice, self.voice_speed)
            
            self.is_assistant_processing = False
            return audio_data
            
        except Exception as e:
            logger.error(f"Failed to process TTS: {e}")
            self.is_assistant_processing = False
            return b""
    
    async def streaming_chat_with_tts(
        self,
        chat_history: List[Dict[str, Any]],
        knowledge_file: Any,
        memories: List[Dict[str, Any]],
        on_text_chunk: Callable[[str], None],
        on_audio_chunk: Callable[[bytes], None],
        on_complete: Callable[[str], None]
    ) -> None:
        """
        Streaming chat with TTS functionality
        """
        try:
            logger.info("Starting streaming chat with TTS")
            
            # For now, just process the text to speech without OpenAI integration
            # This can be enhanced later when OpenAI service is properly integrated
            logger.warning("OpenAI service not available in audio manager - using fallback")
            
            # Simple fallback - just convert the last message to speech
            if chat_history:
                last_message = chat_history[-1].get("content", "")
                if last_message:
                    audio_data = await self.process_text_to_speech(last_message)
                    if audio_data:
                        on_audio_chunk(audio_data)
            
            on_complete("Audio processing completed")
            
        except Exception as e:
            logger.error(f"Failed to stream chat with TTS: {e}")
            raise
    
    def get_audio_status(self) -> Dict[str, Any]:
        """
        Get current audio status
        """
        return {
            "is_recording": self.is_recording,
            "is_audio_playing": self.is_audio_playing,
            "is_processing_transcript": self.is_processing_transcript,
            "is_assistant_processing": self.is_assistant_processing,
            "transcript": self.transcript,
            "audio_queue_length": len(self.audio_queue),
            "is_playing_from_queue": self.is_playing_from_queue
        }
    
    def reset_audio_state(self) -> None:
        """
        Reset audio state to initial values
        """
        try:
            self.is_recording = False
            self.is_audio_playing = False
            self.is_processing_transcript = False
            self.is_assistant_processing = False
            self.transcript = ""
            self.audio_queue.clear()
            self.is_playing_from_queue = False
            
            logger.info("Audio state reset")
            
        except Exception as e:
            logger.error(f"Failed to reset audio state: {e}")
