"""
ElevenLabs Service - Simplified version without complex imports
"""
import json
import logging
import asyncio
from typing import Dict, Any, Optional
import httpx
import os

logger = logging.getLogger(__name__)

class ElevenLabsService:
    """
    Simplified ElevenLabs Service
    """
    
    def __init__(self):
        self.api_key = os.getenv("ELEVENLABS_API_KEY", "")
        self.base_url = "https://api.elevenlabs.io/v1"
        
        # ElevenLabs Voices
        self.available_voices = {
            "Rachel": "21m00Tcm4TlvDq8ikWAM",
            "Drew": "29vD33N1CtxCmqQRPOHJ",
            "Clyde": "2EiwWnXFnvU5JabPnv8n",
            "Paul": "5Q0t7uMcjvnagumLfvZi",
            "Domi": "AZnzlk1XvdvUeBnXmlld",
            "Dave": "CYw3kZ02Hs0563khs1Fj",
            "Fin": "D38z5RcWu1voky8WS1ja",
            "Sarah": "EXAVITQu4vr4xnSDxMaL",
            "Antoni": "ErXwobaYiN019PkySvjV",
            "Thomas": "GBv7mTt0atIp3Br8iWZE",
            "Charlie": "IKne3meq5aSn9XLyUdCD",
            "Emily": "LcfcDJNUP1GQjkzn1xUU",
            "Elli": "MF3mGyEYCl7XYWbV9V6O",
            "Callum": "N2lVS1w4EtoT3dr4eOWO",
            "Patrick": "ODq5zmih8GrVes37Dizd",
            "Harry": "SOYHLrjzK2X1ezoPC6cr",
            "Liam": "TX3LPaxmHKxFdv7VOQHJ",
            "Dorothy": "ThT5KcBeYPX3keUQqHPh",
            "Josh": "TxGEqnHWrfWFTfGW9XjX",
            "Arnold": "VR6AewLTigWG4xSOukaG",
            "Adam": "pNInz6obpgDQGcFmaJgB",
            "Nicole": "piTKgcLEGmPE4e6mEKli",
            "Jessie": "t0jbNlBVZ17f02VDIeMI",
            "Ryan": "wViXBPUzp2ZZixB1xQuM",
            "Sam": "yoZ06aMxZJJ28mfd3POQ",
            "Kate": "w9rPM8AIZle60Nbpw7nl",
            "Jarnathan": "c6SfcYrb2t09NHXiT80T",
            "Riya": "wlmwDR77ptH6bKHZui0l",
            "Moses": "uPdPVJPZIryn3WAH8mKG",
            "Chuck": "IKne3meq5aSn9XLyUdCD",
            "Mary": "EXAVITQu4vr4xnSDxMaL"
        }
        
        self.default_voice_name = "Rachel"
        self.voice_settings = {
            "stability": 0.7,
            "similarity_boost": 0.8,
            "speed": 1.0,
            "style": 0.0,
            "use_speaker_boost": True
        }
        self.audio_format = "mp3_22050_32"
    
    async def tts_request(
        self, 
        text: str, 
        voice: str = "default",
        voice_speed: float = 1.0
    ) -> bytes:
        """
        Send TTS request to ElevenLabs
        """
        try:
            logger.info(f"Sending ElevenLabs TTS Request: '{text[:50]}...'")
            
            # Get voice ID
            if voice == "default":
                voice_id = self.available_voices.get(self.default_voice_name)
            else:
                voice_id = self.available_voices.get(voice, self.available_voices[self.default_voice_name])
            
            if not voice_id:
                raise ValueError(f"Voice '{voice}' not found")
            
            url = f"{self.base_url}/text-to-speech/{voice_id}/stream"
            headers = {
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
                "xi-api-key": self.api_key
            }
            
            # Prepare voice settings with speed
            voice_settings = self.voice_settings.copy()
            voice_settings["speed"] = voice_speed
            
            request_body = {
                "text": text,
                "model_id": "eleven_turbo_v2_5",
                "voice_settings": voice_settings,
                "output_format": self.audio_format,
                "optimize_streaming_latency": 3
            }
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    url, 
                    headers=headers, 
                    json=request_body
                )
                
                if response.status_code != 200:
                    logger.error(f"ElevenLabs TTS request failed with status {response.status_code}")
                    logger.error(f"Response body: {response.text}")
                    raise Exception(f"ElevenLabs API error: {response.status_code}")
                
                logger.info(f"ElevenLabs TTS request successful with {len(response.content)} bytes")
                return response.content
                
        except Exception as e:
            logger.error(f"Failed to process TTS request: {e}")
            raise
    
    def get_available_voices(self) -> Dict[str, str]:
        """Get available voices"""
        return self.available_voices.copy()
    
    def set_voice(self, voice_name: str) -> bool:
        """Set voice selection"""
        if voice_name in self.available_voices:
            self.default_voice_name = voice_name
            return True
        return False



