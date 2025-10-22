import os
import json
from typing import Dict, Any

# Load settings from local.settings.json for Azure Functions
def load_local_settings():
    try:
        with open('local.settings.json', 'r') as f:
            settings = json.load(f)
            return settings.get('Values', {})
    except FileNotFoundError:
        return {}

# Load settings from local.settings.json
local_settings = load_local_settings()

def get_setting(key: str, default: str = None) -> str:
    """Get setting from environment variable first, then local.settings.json"""
    return os.getenv(key) or local_settings.get(key, default)

class AppConfiguration:
    # Azure OpenAI - Use local.settings.json for Azure Functions
    OPENAI_API_KEY = get_setting("OPENAI_API_KEY")
    OPENAI_ENDPOINT = get_setting("OPENAI_ENDPOINT")
    OPENAI_DEPLOYMENT_NAME = get_setting("OPENAI_DEPLOYMENT_NAME", "gpt-4")
    
    # Azure AI Speech
    SPEECH_KEY = get_setting("SPEECH_KEY")
    SPEECH_REGION = get_setting("SPEECH_REGION")
    
    # Cosmos DB
    COSMOS_DB_ENDPOINT = get_setting("COSMOS_DB_ENDPOINT")
    COSMOS_DB_KEY = get_setting("COSMOS_DB_KEY")
    COSMOS_DB_DATABASE = get_setting("COSMOS_DB_DATABASE", "abide")
    
    # Azure Cache for Redis
    REDIS_CONNECTION_STRING = get_setting("REDIS_CONNECTION_STRING")
    
    # Azure Blob Storage
    BLOB_STORAGE_CONNECTION_STRING = get_setting("BLOB_STORAGE_CONNECTION_STRING")
    BLOB_CONTAINER_NAME = get_setting("BLOB_CONTAINER_NAME", "abide2-audio")
    
    # Azure AI Search
    SEARCH_ENDPOINT = get_setting("SEARCH_ENDPOINT")
    SEARCH_KEY = get_setting("SEARCH_KEY")
    SEARCH_INDEX_NAME = get_setting("SEARCH_INDEX_NAME", "knowledge-base")
    
    # Azure SignalR
    SIGNALR_CONNECTION_STRING = get_setting("SIGNALR_CONNECTION_STRING")
    
    # Azure Notification Hubs
    NOTIFICATION_HUB_CONNECTION_STRING = get_setting("NOTIFICATION_HUB_CONNECTION_STRING")
    NOTIFICATION_HUB_NAME = get_setting("NOTIFICATION_HUB_NAME")
    
    # Azure Service Bus
    SERVICE_BUS_CONNECTION_STRING = get_setting("SERVICE_BUS_CONNECTION_STRING")
    
    # Azure Event Grid
    EVENT_GRID_TOPIC_ENDPOINT = get_setting("EVENT_GRID_TOPIC_ENDPOINT")
    EVENT_GRID_KEY = get_setting("EVENT_GRID_KEY")
    
    # API Management
    API_MANAGEMENT_ENDPOINT = get_setting("API_MANAGEMENT_ENDPOINT")
    API_MANAGEMENT_KEY = get_setting("API_MANAGEMENT_KEY")
    
    # ElevenLabs
    ELEVENLABS_API_KEY = get_setting("ELEVENLABS_API_KEY")
    
    # ElevenLabs API Configuration
    class API:
        class ElevenLabs:
            baseURL = "https://api.elevenlabs.io/v1"
    
    # ElevenLabs Voices
    ELEVENLABS_VOICES = {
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
        "Sam": "yoZ06aMxZJJ28mfd3POQ"
    }
    
    # Default voice
    DEFAULT_VOICE = "Rachel"
    
    # Voice settings
    VOICE_SETTINGS = {
        "stability": 0.5,
        "similarity_boost": 0.5,
        "style": 0.0,
        "use_speaker_boost": True
    }
    
    # Audio format
    AUDIO_FORMAT = "mp3_22050_32"
    
    # Voice Configuration
    VOICE_SETTINGS = {
        "stability": 0.7,
        "similarity_boost": 0.8,
        "speed": 1.0,
        "style": 0.0,
        "use_speaker_boost": True
    }
    
    KNOWLEDGE_CATEGORIES = [
        "personal", "family", "health", "activities", 
        "events", "today", "emotional", "communication", 
        "current_concerns"
    ]
    
    @classmethod
    def get_headers(cls) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "User-Agent": "Abide2-Python/1.0"
        }
    
    @classmethod
    def get_openai_headers(cls) -> Dict[str, str]:
        headers = cls.get_headers()
        headers["api-key"] = cls.OPENAI_API_KEY
        return headers
