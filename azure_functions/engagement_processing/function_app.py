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
        logger.info(f"Engagement processing function initialized successfully. Health: {health_status['overall_health']}")
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        # Continue with degraded functionality
else:
    logger.warning("Service manager not available - running in degraded mode")

# HTTP Trigger Function
async def main(req: HttpRequest) -> HttpResponse:
    """
    HTTP trigger for real-time engagement processing
    """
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
            
            if action == "track_engagement":
                return await track_engagement(user_id, req_body)
            elif action == "get_engagement_stats":
                return await get_engagement_stats(user_id, req_body)
            elif action == "update_preferences":
                return await update_preferences(user_id, req_body)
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
        logger.error(f"Error in engagement processing HTTP function: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Engagement processing error: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

# Timer Trigger Function removed - using HTTP trigger only

# HTTP Action Functions
async def track_engagement(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        engagement_type = request_data.get("type")
        data = request_data.get("data", {})
        
        if not engagement_type:
            return HttpResponse(
                json.dumps({"error": "type is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        # Create engagement record
        engagement = {
            "id": f"{user_id}_{datetime.now().timestamp()}",
            "user_id": user_id,
            "type": engagement_type,
            "data": data,
            "timestamp": datetime.now().isoformat()
        }
        
        # Store in database
        if cosmos_service:
            try:
                await cosmos_service.save_engagement(user_id, engagement)
            except Exception as e:
                logger.warning(f"Failed to save engagement to Cosmos: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Engagement tracked successfully",
                "engagement": engagement,
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error tracking engagement: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to track engagement: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def get_engagement_stats(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        time_period = request_data.get("time_period", "7d")
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service:
            try:
                stats = await cosmos_service.get_engagement_stats(user_id, time_period)
            except Exception as e:
                logger.warning(f"Failed to get engagement stats from Cosmos: {e}")
                stats = {"total_engagements": 0, "types": {}}
        else:
            stats = {"total_engagements": 0, "types": {}}
        
        return HttpResponse(
            json.dumps({
                "stats": stats,
                "time_period": time_period,
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting engagement stats: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to get engagement stats: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def update_preferences(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        preferences = request_data.get("preferences", {})
        
        if not preferences:
            return HttpResponse(
                json.dumps({"error": "preferences are required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        # Update user preferences
        preference_data = {
            "id": f"{user_id}_preferences",
            "user_id": user_id,
            "preferences": preferences,
            "updated_at": datetime.now().isoformat()
        }
        
        if cosmos_service:
            try:
                await cosmos_service.update_user_preferences(preference_data)
            except Exception as e:
                logger.warning(f"Failed to update preferences in Cosmos: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Preferences updated successfully",
                "preferences": preferences,
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating preferences: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to update preferences: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

# Timer Analytics Functions
async def process_engagement_analytics() -> None:
    """
    Process engagement analytics for all users
    """
    try:
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if not cosmos_service:
            logger.warning("Cosmos service not available for analytics processing")
            return
        
        # Get all users (simplified - in production you'd paginate)
        users = await cosmos_service.get_all_users(limit=1000)
        
        logger.info(f"Processing engagement analytics for {len(users)} users")
        
        for user in users:
            try:
                user_id = user.get("id")
                if not user_id:
                    continue
                
                # Calculate engagement metrics
                metrics = await calculate_user_engagement_metrics(user_id)
                
                # Update user engagement summary
                await update_user_engagement_summary(user_id, metrics)
                
            except Exception as e:
                logger.error(f"Failed to process analytics for user {user.get('id', 'unknown')}: {e}")
        
    except Exception as e:
        logger.error(f"Error processing engagement analytics: {e}")

async def calculate_user_engagement_metrics(user_id: str) -> Dict[str, Any]:
    """
    Calculate engagement metrics for a specific user
    """
    try:
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if not cosmos_service:
            return {"error": "Service not available"}
        
        # Get user's engagement data for the last 30 days
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        engagements = await cosmos_service.get_user_engagements(
            user_id, 
            start_date.isoformat(), 
            end_date.isoformat()
        )
        
        # Calculate metrics
        total_engagements = len(engagements)
        engagement_types = {}
        daily_activity = {}
        
        for engagement in engagements:
            # Count by type
            engagement_type = engagement.get("type", "unknown")
            engagement_types[engagement_type] = engagement_types.get(engagement_type, 0) + 1
            
            # Count by day
            engagement_date = engagement.get("timestamp", "")
            if engagement_date:
                date_key = engagement_date[:10]  # YYYY-MM-DD
                daily_activity[date_key] = daily_activity.get(date_key, 0) + 1
        
        # Calculate engagement score (simplified algorithm)
        engagement_score = min(100, (total_engagements * 2) + (len(engagement_types) * 5))
        
        metrics = {
            "total_engagements": total_engagements,
            "engagement_types": engagement_types,
            "daily_activity": daily_activity,
            "engagement_score": engagement_score,
            "period_days": 30,
            "calculated_at": datetime.now().isoformat()
        }
        
        return metrics
        
    except Exception as e:
        logger.error(f"Error calculating engagement metrics for user {user_id}: {e}")
        return {"error": str(e)}

async def update_user_engagement_summary(user_id: str, metrics: Dict[str, Any]) -> None:
    """
    Update user's engagement summary with calculated metrics
    """
    try:
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        
        if not cosmos_service:
            logger.warning("Cosmos service not available for updating engagement summary")
            return
        
        # Create engagement summary
        summary = {
            "id": f"{user_id}_engagement_summary",
            "user_id": user_id,
            "metrics": metrics,
            "updated_at": datetime.now().isoformat()
        }
        
        # Save to database
        await cosmos_service.save_engagement_summary(summary)
        logger.info(f"Updated engagement summary for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error updating engagement summary for user {user_id}: {e}")
