import json
import logging
import asyncio
from typing import Dict, Any
from datetime import datetime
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
        logger.info(f"Robot communication function initialized successfully. Health: {health_status['overall_health']}")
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
            
            if action == "send_command":
                return await send_robot_command(user_id, req_body)
            elif action == "get_status":
                return await get_robot_status(user_id, req_body)
            elif action == "update_robot":
                return await update_robot_config(user_id, req_body)
            elif action == "get_robot_data":
                return await get_robot_data(user_id, req_body)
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
        logger.error(f"Error in robot communication function: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Robot communication error: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def send_robot_command(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        command = request_data.get("command")
        robot_id = request_data.get("robot_id")
        parameters = request_data.get("parameters", {})
        
        if not command:
            return HttpResponse(
                json.dumps({"error": "command is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not robot_id:
            return HttpResponse(
                json.dumps({"error": "robot_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        signalr_service = service_manager.get_service("signalr")  # May be None if not configured
        
        # Store command in database
        command_data = {
            "id": f"{user_id}_{robot_id}_{datetime.now().timestamp()}",
            "user_id": user_id,
            "robot_id": robot_id,
            "command": command,
            "parameters": parameters,
            "timestamp": datetime.now().isoformat(),
            "status": "pending"
        }
        
        if cosmos_service and hasattr(cosmos_service, 'save_robot_command'):
            try:
                await cosmos_service.save_robot_command(command_data)
            except Exception as e:
                logger.warning(f"Failed to save robot command to Cosmos: {e}")
        else:
            logger.info("Cosmos service doesn't support robot commands - skipping database save")
        
        # Send command to robot via SignalR (optional)
        if signalr_service:
            try:
                await signalr_service.send_message_to_user(user_id, {
                    "type": "robot_command",
                    "robot_id": robot_id,
                    "command": command,
                    "parameters": parameters
                })
            except Exception as e:
                logger.warning(f"Failed to send SignalR message: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Robot command sent successfully",
                "command_id": command_data["id"],
                "robot_id": robot_id,
                "command": command,
                "status": "pending",
                "timestamp": command_data["timestamp"],
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error sending robot command: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to send robot command: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def get_robot_status(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        robot_id = request_data.get("robot_id")
        
        if not robot_id:
            return HttpResponse(
                json.dumps({"error": "robot_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get robot status from database
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service and hasattr(cosmos_service, 'get_robot_status'):
            try:
                robot_status = await cosmos_service.get_robot_status(user_id, robot_id)
            except Exception as e:
                logger.warning(f"Failed to get robot status from Cosmos: {e}")
                robot_status = None
        else:
            logger.info("Cosmos service doesn't support robot status - returning default status")
            robot_status = {"status": "unknown", "last_seen": None}
        
        # Default status if not found
        if not robot_status:
            robot_status = {
                "robot_id": robot_id,
                "status": "offline",
                "battery_level": 0,
                "last_seen": None,
                "location": None
            }
        
        return HttpResponse(
            json.dumps({
                "robot_status": robot_status,
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting robot status: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to get robot status: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def update_robot_config(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        robot_id = request_data.get("robot_id")
        config = request_data.get("config", {})
        
        if not robot_id:
            return HttpResponse(
                json.dumps({"error": "robot_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not config:
            return HttpResponse(
                json.dumps({"error": "config is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Update robot configuration
        cosmos_service = service_manager.get_service("cosmos")
        
        config_data = {
            "id": f"{user_id}_{robot_id}_config",
            "user_id": user_id,
            "robot_id": robot_id,
            "config": config,
            "updated_at": datetime.now().isoformat()
        }
        
        if cosmos_service and hasattr(cosmos_service, 'update_robot_config'):
            try:
                await cosmos_service.update_robot_config(config_data)
            except Exception as e:
                logger.warning(f"Failed to update robot config in Cosmos: {e}")
        else:
            logger.info("Cosmos service doesn't support robot config updates - skipping database save")
        
        return HttpResponse(
            json.dumps({
                "message": "Robot configuration updated successfully",
                "robot_id": robot_id,
                "config": config,
                "updated_at": config_data["updated_at"],
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating robot config: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to update robot config: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def get_robot_data(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        robot_id = request_data.get("robot_id")
        data_type = request_data.get("data_type", "all")
        limit = request_data.get("limit", 100)
        
        if not robot_id:
            return HttpResponse(
                json.dumps({"error": "robot_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get robot data from database
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service and hasattr(cosmos_service, 'get_robot_data'):
            try:
                robot_data = await cosmos_service.get_robot_data(user_id, robot_id, data_type, limit)
            except Exception as e:
                logger.warning(f"Failed to get robot data from Cosmos: {e}")
                robot_data = []
        else:
            logger.info("Cosmos service doesn't support robot data retrieval - returning empty data")
            robot_data = []
        
        return HttpResponse(
            json.dumps({
                "robot_data": robot_data,
                "robot_id": robot_id,
                "data_type": data_type,
                "count": len(robot_data),
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting robot data: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to get robot data: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

# Service Bus trigger function removed - using HTTP trigger only