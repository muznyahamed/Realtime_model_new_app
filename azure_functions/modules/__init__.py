"""
Abide Azure Functions Modules Package
====================================

This package contains all the service modules for the Abide Azure Functions application.
Each module provides specific functionality for the Abide AI assistant.

Modules:
- ai_services: OpenAI and Speech services
- audio_system: Audio processing and management
- communication: Notification and SignalR services
- data_services: Database, cache, storage, and search services
- engagement_system: User engagement and preferences
- events: Event Grid and Service Bus services
- knowledge_system: Knowledge management and memory
- notification_system: Notification handling
- reminder_system: Reminder management and parsing
- robot_communication: Robot communication services
- user_management: User and chat management
- service_manager: Centralized service initialization and management

This package is designed for Azure Functions deployment and provides
all necessary services for the Abide application.

For deployment, import specific modules as needed rather than importing all at once.
"""

# Only import the service manager by default for deployment
from .service_manager import ServiceManager

__all__ = ['ServiceManager']

__version__ = "1.0.0"
__author__ = "Abide Development Team"
