import os
from typing import Dict, Any
from .keyvault_config import keyvault_config

class ProductionConfiguration:
    """Production configuration that reads from Key Vault with environment variable fallback"""
    
    # Initialize Key Vault client
    _keyvault = keyvault_config
    
    # Azure OpenAI
    OPENAI_API_KEY = _keyvault.get_secret("openai-api-key", "OPENAI_API_KEY")
    OPENAI_ENDPOINT = _keyvault.get_secret("openai-endpoint", "OPENAI_ENDPOINT")
    OPENAI_DEPLOYMENT_NAME = _keyvault.get_secret("openai-deployment-name", "OPENAI_DEPLOYMENT_NAME") or "gpt-4"
    
    # Azure AI Speech
    SPEECH_KEY = _keyvault.get_secret("speech-key", "SPEECH_KEY")
    SPEECH_REGION = _keyvault.get_secret("speech-region", "SPEECH_REGION")
    
    # Cosmos DB
    COSMOS_DB_ENDPOINT = _keyvault.get_secret("cosmos-db-endpoint", "COSMOS_DB_ENDPOINT")
    COSMOS_DB_KEY = _keyvault.get_secret("cosmos-db-key", "COSMOS_DB_KEY")
    COSMOS_DB_DATABASE = _keyvault.get_secret("cosmos-db-database", "COSMOS_DB_DATABASE") or "abide2"
    
    # Azure Cache for Redis
    REDIS_CONNECTION_STRING = _keyvault.get_secret("redis-connection-string", "REDIS_CONNECTION_STRING")
    
    # Azure Blob Storage
    BLOB_STORAGE_CONNECTION_STRING = _keyvault.get_secret("blob-storage-connection-string", "BLOB_STORAGE_CONNECTION_STRING")
    BLOB_CONTAINER_NAME = _keyvault.get_secret("blob-container-name", "BLOB_CONTAINER_NAME") or "abide2-audio"
    
    # Azure AI Search
    SEARCH_ENDPOINT = _keyvault.get_secret("search-endpoint", "SEARCH_ENDPOINT")
    SEARCH_KEY = _keyvault.get_secret("search-key", "SEARCH_KEY")
    SEARCH_INDEX_NAME = _keyvault.get_secret("search-index-name", "SEARCH_INDEX_NAME") or "knowledge-base"
    
    # Azure SignalR
    SIGNALR_CONNECTION_STRING = _keyvault.get_secret("signalr-connection-string", "SIGNALR_CONNECTION_STRING")
    
    # Azure Notification Hubs
    NOTIFICATION_HUB_CONNECTION_STRING = _keyvault.get_secret("notification-hub-connection-string", "NOTIFICATION_HUB_CONNECTION_STRING")
    NOTIFICATION_HUB_NAME = _keyvault.get_secret("notification-hub-name", "NOTIFICATION_HUB_NAME")
    
    # Azure Service Bus
    SERVICE_BUS_CONNECTION_STRING = _keyvault.get_secret("service-bus-connection-string", "SERVICE_BUS_CONNECTION_STRING")
    
    # Azure Event Grid
    EVENT_GRID_TOPIC_ENDPOINT = _keyvault.get_secret("event-grid-topic-endpoint", "EVENT_GRID_TOPIC_ENDPOINT")
    EVENT_GRID_KEY = _keyvault.get_secret("event-grid-key", "EVENT_GRID_KEY")
    
    # API Management
    API_MANAGEMENT_ENDPOINT = _keyvault.get_secret("api-management-endpoint", "API_MANAGEMENT_ENDPOINT")
    API_MANAGEMENT_KEY = _keyvault.get_secret("api-management-key", "API_MANAGEMENT_KEY")
    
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
        "currentConcerns"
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
    
    @classmethod
    def validate_config(cls) -> Dict[str, bool]:
        """Validate that all required configuration is present"""
        return {
            "openai_api_key": bool(cls.OPENAI_API_KEY),
            "openai_endpoint": bool(cls.OPENAI_ENDPOINT),
            "cosmos_endpoint": bool(cls.COSMOS_DB_ENDPOINT),
            "cosmos_key": bool(cls.COSMOS_DB_KEY),
            "redis_connection": bool(cls.REDIS_CONNECTION_STRING),
            "blob_connection": bool(cls.BLOB_STORAGE_CONNECTION_STRING),
            "search_endpoint": bool(cls.SEARCH_ENDPOINT),
            "search_key": bool(cls.SEARCH_KEY)
        }
