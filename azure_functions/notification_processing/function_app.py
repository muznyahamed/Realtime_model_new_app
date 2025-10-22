import json
import logging
import asyncio
from typing import Dict, Any
from datetime import datetime, timedelta
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'modules'))

logger = logging.getLogger(__name__)

# Import only the service manager to avoid import issues
try:
    from modules.service_manager import service_manager
except ImportError as e:
    logger.error(f"Failed to import service_manager: {e}")
    service_manager = None

# Initialize services with error handling
if service_manager:
    try:
        # Initialize service manager
        service_manager.initialize_services()
        health_status = service_manager.get_health_status()
        logger.info(f"Notification processing function initialized successfully. Health: {health_status['overall_health']}")
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        # Continue with degraded functionality
else:
    logger.warning("Service manager not available - running in degraded mode")

async def main(req: HttpRequest) -> HttpResponse:
    try:
        method = req.method
        
        # Parse JSON with error handling
        try:
            if req.get_body():
                req_body = req.get_json()
            else:
                req_body = {}
        except Exception as e:
            logger.error(f"Invalid JSON in request: {e}")
            return HttpResponse(
                json.dumps({"error": "Invalid JSON format"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Ensure req_body is a dictionary
        if not isinstance(req_body, dict):
            logger.error(f"Request body is not a dictionary: {type(req_body)}")
            return HttpResponse(
                json.dumps({"error": "Request body must be a JSON object"}),
                status_code=400,
                mimetype="application/json"
            )
        
        user_id = req_body.get("user_id")
        if not user_id:
            return HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if method == "POST":
            action = req_body.get("action")
            
            if action == "send_notification":
                return await send_notification(user_id, req_body)
            elif action == "schedule_notification":
                return await schedule_notification(user_id, req_body)
            elif action == "cancel_notification":
                return await cancel_notification(user_id, req_body)
            elif action == "get_notifications":
                return await get_notifications(user_id, req_body)
            else:
                return HttpResponse(
                    json.dumps({"error": f"Unknown action: {action}"}),
                    status_code=400,
                    mimetype="application/json"
                )
        
        return HttpResponse(
            json.dumps({"error": f"Method {method} not supported"}),
            status_code=405,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error in notification processing function: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Notification processing error: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def send_notification(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        title = request_data.get("title")
        message = request_data.get("message")
        notification_type = request_data.get("type", "info")
        priority = request_data.get("priority", "normal")
        
        if not title:
            return HttpResponse(
                json.dumps({"error": "title is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not message:
            return HttpResponse(
                json.dumps({"error": "message is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        notification_service = service_manager.get_service("notification")
        signalr_service = service_manager.get_service("signalr")
        cosmos_service = service_manager.get_service("cosmos")
        
        # Create notification
        notification = {
            "id": f"{user_id}_{datetime.now().timestamp()}",
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": notification_type,
            "priority": priority,
            "status": "sent",
            "created_at": datetime.now().isoformat(),
            "sent_at": datetime.now().isoformat()
        }
        
        # Send via notification service (optional)
        if notification_service:
            try:
                await notification_service.send_push_notification(
                    user_id, title, message, notification_type
                )
            except Exception as e:
                logger.warning(f"Failed to send push notification: {e}")
        
        # Send via SignalR (optional)
        if signalr_service:
            try:
                await signalr_service.send_message_to_user(user_id, {
                    "type": "notification",
                    "notification": notification
                })
            except Exception as e:
                logger.warning(f"Failed to send SignalR notification: {e}")
        
        # Store in database (optional)
        if cosmos_service:
            try:
                await cosmos_service.save_notification(user_id, notification)
            except Exception as e:
                logger.warning(f"Failed to save notification to Cosmos: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Notification sent successfully",
                "notification": notification,
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error sending notification: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to send notification: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def schedule_notification(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        title = request_data.get("title")
        message = request_data.get("message")
        scheduled_time = request_data.get("scheduled_time")
        notification_type = request_data.get("type", "info")
        priority = request_data.get("priority", "normal")
        
        if not title:
            return HttpResponse(
                json.dumps({"error": "title is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not message:
            return HttpResponse(
                json.dumps({"error": "message is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not scheduled_time:
            return HttpResponse(
                json.dumps({"error": "scheduled_time is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Parse scheduled time
        try:
            if isinstance(scheduled_time, str):
                scheduled_datetime = datetime.fromisoformat(scheduled_time.replace('Z', '+00:00'))
            else:
                scheduled_datetime = datetime.fromtimestamp(scheduled_time)
        except Exception as e:
            return HttpResponse(
                json.dumps({"error": f"Invalid scheduled_time format: {e}"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        # Create scheduled notification
        notification = {
            "id": f"{user_id}_{datetime.now().timestamp()}",
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": notification_type,
            "priority": priority,
            "status": "scheduled",
            "scheduled_time": scheduled_datetime.isoformat(),
            "created_at": datetime.now().isoformat()
        }
        
        # Store in database
        if cosmos_service:
            try:
                await cosmos_service.save_notification(user_id, notification)
            except Exception as e:
                logger.warning(f"Failed to save scheduled notification to Cosmos: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Notification scheduled successfully",
                "notification": notification,
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error scheduling notification: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to schedule notification: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def cancel_notification(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        notification_id = request_data.get("notification_id")
        
        if not notification_id:
            return HttpResponse(
                json.dumps({"error": "notification_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service:
            try:
                success = await cosmos_service.cancel_notification(user_id, notification_id)
            except Exception as e:
                logger.warning(f"Failed to cancel notification in Cosmos: {e}")
                success = False
        else:
            success = False
        
        if not success:
            return HttpResponse(
                json.dumps({"error": "Notification not found or cancel failed"}),
                status_code=404,
                mimetype="application/json"
            )
        
        return HttpResponse(
            json.dumps({
                "message": "Notification cancelled successfully",
                "notification_id": notification_id,
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error cancelling notification: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to cancel notification: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def get_notifications(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        status = request_data.get("status", "all")
        limit = request_data.get("limit", 50)
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service:
            try:
                notifications = await cosmos_service.get_user_notifications(user_id, status, limit)
            except Exception as e:
                logger.warning(f"Failed to get notifications from Cosmos: {e}")
                notifications = []
        else:
            notifications = []
        
        return HttpResponse(
            json.dumps({
                "notifications": notifications,
                "status": status,
                "count": len(notifications),
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting notifications: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to get notifications: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

# Timer and Service Bus trigger functions removed - using HTTP trigger only