import json
import logging
from datetime import datetime
from typing import Dict, Any
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'modules'))

logger = logging.getLogger(__name__)

# Import service manager
try:
    from modules.service_manager import service_manager
except ImportError as e:
    logger.error(f"Failed to import service_manager: {e}")
    service_manager = None

async def main(req: HttpRequest) -> HttpResponse:
    try:
        method = req.method
        logger.info(f"Config management function called with method: {req.method}")
        
        # Handle different HTTP methods
        if method != "POST":
            return HttpResponse(
                json.dumps({"error": f"Method {method} not allowed. Only POST is supported."}),
                status_code=405,
                mimetype="application/json"
            )
        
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
        
        if method == "POST":
            action = req_body.get("action")
            
            if action == "update_follow_up_keywords":
                keywords = req_body.get("keywords", [])
                return await update_follow_up_keywords(keywords)
            elif action == "update_follow_up_config":
                config = req_body.get("config", {})
                return await update_follow_up_config(config)
            elif action == "update_timer_config":
                config = req_body.get("config", {})
                return await update_timer_config(config)
            elif action == "get_all_configs":
                return await get_all_configs()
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
        logger.error(f"Error in config management function: {e}")
        return HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )

async def update_follow_up_keywords(keywords: list) -> HttpResponse:
    """
    Update follow-up keywords configuration.
    """
    try:
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        config_doc = {
            "id": "follow_up_keywords",
            "keywords": keywords,
            "updated_at": datetime.utcnow().isoformat(),
            "type": "follow_up_keywords"
        }
        
        await cosmos_service.save_document("config", config_doc, "system")
        
        return HttpResponse(
            json.dumps({
                "message": "Follow-up keywords updated successfully",
                "keywords": keywords
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating follow-up keywords: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to update keywords: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )

async def update_follow_up_config(config: dict) -> HttpResponse:
    """
    Update follow-up configuration.
    """
    try:
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        config_doc = {
            "id": "follow_up_config",
            **config,
            "updated_at": datetime.utcnow().isoformat(),
            "type": "follow_up_config"
        }
        
        await cosmos_service.save_document("config", config_doc, "system")
        
        return HttpResponse(
            json.dumps({
                "message": "Follow-up configuration updated successfully",
                "config": config
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating follow-up config: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to update config: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )

async def update_timer_config(config: dict) -> HttpResponse:
    """
    Update timer configuration.
    """
    try:
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        config_doc = {
            "id": "follow_up_timer_config",
            **config,
            "updated_at": datetime.utcnow().isoformat(),
            "type": "follow_up_timer_config"
        }
        
        await cosmos_service.save_document("config", config_doc, "system")
        
        return HttpResponse(
            json.dumps({
                "message": "Timer configuration updated successfully",
                "config": config
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating timer config: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to update timer config: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )

async def get_all_configs() -> HttpResponse:
    """
    Get all configuration documents.
    """
    try:
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        # Get all config documents
        configs = await cosmos_service.get_documents("config", {"type": {"$exists": True}})
        
        return HttpResponse(
            json.dumps({
                "message": "Configuration retrieved successfully",
                "configs": configs
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting configs: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to get configs: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )
