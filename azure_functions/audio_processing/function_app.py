import azure.functions as func
import json
import logging
import io
import wave
import requests
import os

# Try to import Azure Speech SDK with error handling
try:
    from azure.cognitiveservices.speech import SpeechConfig, SpeechRecognizer, AudioConfig
    from azure.cognitiveservices.speech.audio import AudioStreamFormat, PushAudioInputStream
    SPEECH_SDK_AVAILABLE = True
    logging.info("Azure Speech SDK imported successfully")
except ImportError as e:
    SPEECH_SDK_AVAILABLE = False
    logging.warning(f"Azure Speech SDK not available: {e}")

# Global recognizer for continuous recognition (reused across requests)
active_recognizers = {}

def main(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Audio processing function triggered')
    
    try:
        content_type = req.headers.get('Content-Type', '')
        
        if 'multipart/form-data' in content_type:
            action = req.form.get('action')
            user_id = req.form.get('user_id')
            
            logging.info(f'Action: {action}, User ID: {user_id}')
            
            if action == 'speech_to_text_stream':
                # Handle streaming STT (real-time)
                return handle_streaming_stt(req, user_id)
            
            elif action == 'speech_to_text':
                # Handle one-shot STT (full audio)
                return handle_oneshot_stt(req, user_id)
        
        # Handle TTS requests
        else:
            body = req.get_json()
            action = body.get('action')
            
            if action == 'text_to_speech':
                text = body.get('text')
                voice = body.get('voice', 'Kate')
                voice_speed = body.get('voice_speed', 1.0)
                
                audio_data = generate_speech_with_elevenlabs(text, voice, voice_speed)
                
                return func.HttpResponse(
                    audio_data,
                    status_code=200,
                    mimetype="audio/mpeg"
                )
            
            elif action == 'test_stt':
                # Test STT functionality
                return func.HttpResponse(
                    json.dumps({
                        "message": "STT functionality is available",
                        "speech_sdk_available": SPEECH_SDK_AVAILABLE,
                        "speech_key_configured": bool(os.environ.get("AZURE_SPEECH_KEY")),
                        "speech_region_configured": bool(os.environ.get("AZURE_SPEECH_REGION"))
                    }),
                    status_code=200,
                    mimetype="application/json"
                )
            
            elif action == 'get_audio_status':
                return handle_get_audio_status()
        
    except Exception as e:
        logging.error(f'Error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def handle_streaming_stt(req: func.HttpRequest, user_id: str) -> func.HttpResponse:
    """
    Handle streaming STT - processes audio chunks as they arrive
    Returns partial transcription results
    """
    try:
        if not SPEECH_SDK_AVAILABLE:
            return func.HttpResponse(
                json.dumps({"error": "Speech SDK not available"}),
                status_code=503,
                mimetype="application/json"
            )
            
        audio_file = req.files.get('audio')
        
        if not audio_file:
            return func.HttpResponse(
                json.dumps({"error": "No audio chunk provided"}),
                status_code=400,
                mimetype="application/json"
            )
        
        audio_data = audio_file.read()
        logging.info(f'🎙️ STREAM: Received chunk {len(audio_data)} bytes for user {user_id}')
        
        # Transcribe the chunk
        transcribed_text = transcribe_audio_chunk(audio_data)
        
        logging.info(f'🎙️ STREAM: Transcription: "{transcribed_text}"')
        
        return func.HttpResponse(
            json.dumps({"text": transcribed_text}),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logging.error(f'Streaming STT error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"text": ""}),
            status_code=200,
            mimetype="application/json"
        )


def handle_oneshot_stt(req: func.HttpRequest, user_id: str) -> func.HttpResponse:
    """Handle one-shot STT - full audio file"""
    try:
        if not SPEECH_SDK_AVAILABLE:
            return func.HttpResponse(
                json.dumps({"error": "Speech SDK not available"}),
                status_code=503,
                mimetype="application/json"
            )
            
        audio_file = req.files.get('audio')
        
        if not audio_file:
            return func.HttpResponse(
                json.dumps({"error": "No audio file provided"}),
                status_code=400,
                mimetype="application/json"
            )
        
        audio_data = audio_file.read()
        logging.info(f'Received audio: {len(audio_data)} bytes')
        
        transcribed_text = transcribe_audio_with_azure_fixed(audio_data)
        
        logging.info(f'Transcription result: "{transcribed_text}"')
        
        return func.HttpResponse(
            json.dumps({"text": transcribed_text}),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logging.error(f'One-shot STT error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"text": ""}),
            status_code=200,
            mimetype="application/json"
        )


def transcribe_audio_chunk(audio_data):
    """
    Transcribe a single audio chunk (for streaming)
    Uses Azure Speech SDK's one-shot recognition
    """
    try:
        if not SPEECH_SDK_AVAILABLE:
            logging.error("Speech SDK not available for transcription")
            return ""
            
        speech_key = os.environ.get("AZURE_SPEECH_KEY")
        speech_region = os.environ.get("AZURE_SPEECH_REGION")
        
        if not speech_key or not speech_region:
            logging.error("Azure Speech credentials not configured")
            return ""
        
        # Create speech config with optimized settings
        speech_config = SpeechConfig(subscription=speech_key, region=speech_region)
        speech_config.speech_recognition_language = "en-US"
        speech_config.set_property_by_name("SpeechServiceConnection_InitialSilenceTimeoutMs", "5000")
        speech_config.set_property_by_name("SpeechServiceConnection_EndSilenceTimeoutMs", "500")
        
        # Parse WAV format
        channels = 1
        framerate = 16000  # Default to 16kHz (most common for iOS)
        sample_width = 2   # Default to 16-bit (2 bytes)
        raw_audio = audio_data
        
        try:
            wav_io = io.BytesIO(audio_data)
            with wave.open(wav_io, 'rb') as wav_file:
                channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()
                framerate = wav_file.getframerate()
                n_frames = wav_file.getnframes()
                
                logging.info(f"WAV format: {framerate}Hz, {sample_width*8}bit, {channels}ch, {n_frames} frames")
                
                # Extract raw PCM data (skip WAV header)
                wav_file.rewind()
                wav_file.readframes(0)
                raw_audio = wav_file.readframes(n_frames)
                
                logging.info(f"Raw audio size: {len(raw_audio)} bytes, Duration: {n_frames/framerate:.2f}s")
        except Exception as e:
            logging.warning(f"WAV parsing failed: {e}, using defaults: 16kHz, 16-bit, mono")
            # Try to skip WAV header if present (44 bytes for standard WAV)
            if len(audio_data) > 44 and audio_data[:4] == b'RIFF':
                raw_audio = audio_data[44:]
                logging.info(f"Skipped WAV header, raw audio size: {len(raw_audio)} bytes")
        
        # Check if audio is long enough (at least 0.1 seconds)
        expected_bytes = framerate * sample_width * channels * 0.1  # 0.1 seconds
        if len(raw_audio) < expected_bytes:
            logging.warning(f"Audio chunk too short: {len(raw_audio)} bytes (need ~{expected_bytes} for 0.1s)")
            return ""
        
        # Create audio stream with correct format
        stream_format = AudioStreamFormat(
            samples_per_second=framerate,
            bits_per_sample=sample_width * 8,
            channels=channels
        )
        
        push_stream = PushAudioInputStream(stream_format=stream_format)
        push_stream.write(raw_audio)
        push_stream.close()
        
        audio_config = AudioConfig(stream=push_stream)
        recognizer = SpeechRecognizer(speech_config=speech_config, audio_config=audio_config)
        
        # Perform recognition with timeout
        result = recognizer.recognize_once()
        
        from azure.cognitiveservices.speech import ResultReason
        
        if result.reason == ResultReason.RecognizedSpeech:
            logging.info(f"Recognized: '{result.text}'")
            return result.text.strip()
        elif result.reason == ResultReason.NoMatch:
            logging.warning(f"No speech recognized (NoMatch). Details: {result.no_match_details}")
            return ""
        elif result.reason == ResultReason.Canceled:
            from azure.cognitiveservices.speech import CancellationReason
            cancellation = result.cancellation_details
            logging.error(f"Recognition canceled: {cancellation.reason}, Error: {cancellation.error_details}")
            return ""
        else:
            logging.warning(f"No speech recognized, reason: {result.reason}")
            return ""
        
    except Exception as e:
        logging.error(f'Chunk transcription error: {str(e)}', exc_info=True)
        return ""


def transcribe_audio_with_azure_fixed(audio_data):
    """Full audio transcription (existing code from before)"""
    # Reuse the chunk transcription logic for one-shot
    return transcribe_audio_chunk(audio_data)


def generate_speech_with_elevenlabs(text, voice, speed):
    """Generate speech using ElevenLabs"""
    try:
        elevenlabs_api_key = os.environ.get("ELEVENLABS_API_KEY")
        
        if not elevenlabs_api_key:
            logging.error("ELEVENLABS_API_KEY not configured")
            raise Exception("ElevenLabs API key not configured")
        
        voices = {
            "Kate": "w9rPM8AIZle60Nbpw7nl",
            "Jarnathan": "c6SfcYrb2t09NHXiT80T",
            "Riya": "wlmwDR77ptH6bKHZui0l",
            "Moses": "uPdPVJPZIryn3WAH8mKG",
            "Chuck": "IKne3meq5aSn9XLyUdCD",
            "Mary": "EXAVITQu4vr4xnSDxMaL"
        }
        
        voice_id = voices.get(voice, voices["Kate"])
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream"
        
        headers = {
            "xi-api-key": elevenlabs_api_key,
            "Content-Type": "application/json"
        }
        
        data = {
            "text": text,
            "model_id": "eleven_turbo_v2_5",
            "voice_settings": {
                "stability": 0.7,
                "similarity_boost": 0.8,
                "speed": speed
            }
        }
        
        response = requests.post(url, json=data, headers=headers)
        
        if response.status_code == 200:
            return response.content
        else:
            logging.error(f'ElevenLabs error: {response.status_code}')
            raise Exception(f'TTS failed: {response.status_code}')
        
    except Exception as e:
        logging.error(f'TTS error: {str(e)}')
        raise

def handle_get_audio_status():
    """Get audio processing service status"""
    try:
        status = {
            "status": "available",
            "speech_sdk_available": SPEECH_SDK_AVAILABLE,
            "speech_key_configured": bool(os.environ.get("AZURE_SPEECH_KEY")),
            "speech_region_configured": bool(os.environ.get("AZURE_SPEECH_REGION")),
            "elevenlabs_key_configured": bool(os.environ.get("ELEVENLABS_API_KEY")),
            "features": {
                "speech_to_text": SPEECH_SDK_AVAILABLE and bool(os.environ.get("AZURE_SPEECH_KEY")),
                "text_to_speech": bool(os.environ.get("ELEVENLABS_API_KEY")),
                "streaming_stt": SPEECH_SDK_AVAILABLE and bool(os.environ.get("AZURE_SPEECH_KEY"))
            },
            "active_recognizers": len(active_recognizers)
        }
        
        return func.HttpResponse(
            json.dumps(status),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logging.error(f'Error getting audio status: {str(e)}')
        return func.HttpResponse(
            json.dumps({
                "status": "error",
                "error": str(e)
            }),
            status_code=500,
            mimetype="application/json"
        )