import logging
import asyncio
from typing import Optional, Dict, Any, List
import io
from azure.cognitiveservices.speech import SpeechConfig, SpeechSynthesizer, AudioConfig, SpeechRecognizer, ResultReason
import azure.cognitiveservices.speech as speechsdk

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class SpeechService:
    def __init__(self):
        self.speech_config = SpeechConfig(
            subscription=AppConfiguration.SPEECH_KEY,
            region=AppConfiguration.SPEECH_REGION
        )
        self.speech_config.speech_synthesis_voice_name = "en-US-AriaNeural"
    
    async def text_to_speech(self, text: str, voice: str = "en-US-AriaNeural") -> Optional[bytes]:
        try:
            self.speech_config.speech_synthesis_voice_name = voice
            
            audio_config = AudioConfig(use_default_speaker=False)
            synthesizer = SpeechSynthesizer(
                speech_config=self.speech_config,
                audio_config=audio_config
            )
            
            result = synthesizer.speak_text_async(text).get()
            
            if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
                logger.info(f"TTS completed for text: {text[:50]}...")
                return result.audio_data
            else:
                logger.error(f"TTS failed: {result.reason}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to convert text to speech: {e}")
            return None
    
    async def speech_to_text(self, audio_data: bytes) -> Optional[str]:
        try:
            audio_input = AudioConfig(stream=io.BytesIO(audio_data))
            recognizer = SpeechRecognizer(
                speech_config=self.speech_config,
                audio_config=audio_input
            )
            
            result = recognizer.recognize_once_async().get()
            
            if result.reason == ResultReason.RecognizedSpeech:
                logger.info(f"STT completed: {result.text}")
                return result.text
            elif result.reason == ResultReason.NoMatch:
                logger.warning("No speech could be recognized")
                return None
            else:
                logger.error(f"STT failed: {result.reason}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to convert speech to text: {e}")
            return None
    
    async def continuous_speech_recognition(self, audio_stream, callback) -> None:
        try:
            audio_input = AudioConfig(stream=audio_stream)
            recognizer = SpeechRecognizer(
                speech_config=self.speech_config,
                audio_config=audio_input
            )
            
            def recognized_callback(evt):
                if evt.result.reason == ResultReason.RecognizedSpeech:
                    callback(evt.result.text)
            
            recognizer.recognized.connect(recognized_callback)
            recognizer.start_continuous_recognition_async()
            
        except Exception as e:
            logger.error(f"Failed to start continuous speech recognition: {e}")
    
    async def get_available_voices(self) -> List[Dict[str, str]]:
        try:
            voices = [
                {"name": "en-US-AriaNeural", "display_name": "Aria (Female)"},
                {"name": "en-US-DavisNeural", "display_name": "Davis (Male)"},
                {"name": "en-US-JennyNeural", "display_name": "Jenny (Female)"},
                {"name": "en-US-GuyNeural", "display_name": "Guy (Male)"},
                {"name": "en-US-AmberNeural", "display_name": "Amber (Female)"},
                {"name": "en-US-AshleyNeural", "display_name": "Ashley (Female)"}
            ]
            return voices
        except Exception as e:
            logger.error(f"Failed to get available voices: {e}")
            return []
    
    async def set_voice_settings(self, voice: str, rate: float = 1.0, pitch: float = 0.0) -> bool:
        try:
            self.speech_config.speech_synthesis_voice_name = voice
            
            # Set speech rate and pitch using SSML
            ssml = f"""
            <speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'>
                <voice name='{voice}'>
                    <prosody rate='{rate}' pitch='{pitch}%'>
                        This is a test of the voice settings.
                    </prosody>
                </voice>
            </speak>
            """
            
            # Test the voice settings
            audio_config = AudioConfig(use_default_speaker=False)
            synthesizer = SpeechSynthesizer(
                speech_config=self.speech_config,
                audio_config=audio_config
            )
            
            result = synthesizer.speak_ssml_async(ssml).get()
            return result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted
            
        except Exception as e:
            logger.error(f"Failed to set voice settings: {e}")
            return False
    
    async def create_audio_stream(self, text: str, voice: str = "en-US-AriaNeural") -> Optional[io.BytesIO]:
        try:
            audio_data = await self.text_to_speech(text, voice)
            if audio_data:
                return io.BytesIO(audio_data)
            return None
        except Exception as e:
            logger.error(f"Failed to create audio stream: {e}")
            return None
