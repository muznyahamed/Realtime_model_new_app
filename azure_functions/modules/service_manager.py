import logging
from typing import Dict, Any, Optional
from azure.functions import HttpResponse
import json

logger = logging.getLogger(__name__)

class ServiceManager:
    def __init__(self):
        self.services = {}
        self.initialization_errors = {}
    
    def initialize_services(self):
        """Initialize all services with error handling"""
        try:
            # Import services with individual error handling
            # Only import services that have valid configuration and work
            service_imports = [
                ("cosmos", "data_services.cosmos_service", "CosmosService", "Cosmos DB"),
                ("openai", "ai_services.openai_service", "OpenAIService", "OpenAI"),
                ("blob", "data_services.blob_service", "BlobService", "Blob Storage"),
                ("search", "data_services.search_service", "SearchService", "Azure Cognitive Search"),
                ("notification", "communication.notification_service", "NotificationService", "Notification Hubs"),
                ("elevenlabs", "audio_system.elevenlabs_service", "ElevenLabsService", "ElevenLabs"),
                ("redis", "data_services.redis_service", "RedisService", "Redis Cache"),
                ("speech", "ai_services.speech_service", "SpeechService", "Speech Services"),
                ("signalr", "communication.signalr_service", "SignalRService", "SignalR"),
                ("eventgrid", "events.event_grid_service", "EventGridService", "Event Grid"),
                ("servicebus", "events.service_bus_service", "ServiceBusService", "Service Bus")
            ]
            
            for service_name, module_path, class_name, display_name in service_imports:
                try:
                    # Add current directory to path for relative imports
                    import sys
                    import os
                    current_dir = os.path.dirname(os.path.abspath(__file__))
                    if current_dir not in sys.path:
                        sys.path.insert(0, current_dir)
                    
                    module = __import__(module_path, fromlist=[class_name])
                    service_class = getattr(module, class_name)
                    service_instance = service_class()
                    self.services[service_name] = service_instance
                    logger.info(f" {display_name} initialized successfully")
                except ImportError as e:
                    error_msg = f"Failed to import {display_name}: {str(e)}"
                    logger.warning(error_msg)
                    self.initialization_errors[service_name] = error_msg
                    self.services[service_name] = None
                except Exception as e:
                    error_msg = f"Failed to initialize {display_name}: {str(e)}"
                    logger.error(error_msg)
                    self.initialization_errors[service_name] = error_msg
                    self.services[service_name] = None
            
            return len(self.initialization_errors) == 0
            
        except Exception as e:
            logger.error(f"Critical error during service initialization: {e}")
            return False
    
    def get_service(self, service_name: str):
        """Get a service instance, returns None if not available"""
        return self.services.get(service_name)
    
    def is_service_available(self, service_name: str) -> bool:
        """Check if a service is available"""
        return service_name in self.services and self.services[service_name] is not None
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get health status of all services"""
        available_services = []
        failed_services = []
        
        for service_name, service_instance in self.services.items():
            if service_instance is not None:
                available_services.append(service_name)
            else:
                failed_services.append(service_name)
        
        status = {
            "overall_health": len(self.initialization_errors) == 0,
            "services": {},
            "available_services": available_services,
            "failed_services": failed_services,
            "errors": self.initialization_errors
        }
        
        for service_name, service_instance in self.services.items():
            status["services"][service_name] = {
                "available": service_instance is not None,
                "status": "Available" if service_instance is not None else "Failed",
                "error": self.initialization_errors.get(service_name)
            }
        
        return status
    
    def create_error_response(self, error_message: str, status_code: int = 500) -> HttpResponse:
        """Create a standardized error response"""
        return HttpResponse(
            json.dumps({
                "error": error_message,
                "service_health": self.get_health_status()
            }),
            status_code=status_code,
            mimetype="application/json"
        )

# Global service manager instance
service_manager = ServiceManager()
