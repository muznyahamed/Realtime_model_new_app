"""
User Management Module
User management functionality
Handles user data, authentication, and chat functionality
"""
from .user_model import User, ChatMessage
from .user_service import UserService

__all__ = ["User", "ChatMessage", "UserService"]
