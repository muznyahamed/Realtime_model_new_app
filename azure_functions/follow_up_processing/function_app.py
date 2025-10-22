import json
import logging
import asyncio
from datetime import datetime, timedelta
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
        logger.info(f"Follow-up processing function called with method: {req.method}")
        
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
            
            if action == "check_due_follow_ups":
                return await check_due_follow_ups()
            elif action == "send_follow_up":
                user_id = req_body.get("user_id")
                follow_up_id = req_body.get("follow_up_id")
                if not user_id or not follow_up_id:
                    return HttpResponse(
                        json.dumps({"error": "user_id and follow_up_id are required"}),
                        status_code=400,
                        mimetype="application/json"
                    )
                return await send_follow_up_notification(user_id, follow_up_id)
            elif action == "create_follow_up":
                user_id = req_body.get("user_id")
                message = req_body.get("message")
                if not user_id or not message:
                    return HttpResponse(
                        json.dumps({"error": "user_id and message are required"}),
                        status_code=400,
                        mimetype="application/json"
                    )
                return await create_follow_up_from_event(user_id, message)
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
        logger.error(f"Error in follow-up processing function: {e}")
        return HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )

async def create_follow_up_from_event(user_id: str, message: str) -> HttpResponse:
    """
    Create follow-up data from event message
    """
    try:
        # Get cosmos service
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        # Parse event message to extract details
        event_details = await parse_event_message(message)
        
        if not event_details:
            return HttpResponse(
                json.dumps({"error": "Could not parse event from message"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Calculate follow-up time (typically 24 hours after event)
        follow_up_time = calculate_follow_up_time(event_details)
        
        # Generate follow-up question
        follow_up_question = generate_follow_up_question(event_details)
        
        # Create follow-up document
        follow_up_id = f"followup_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        follow_up_data = {
            "id": follow_up_id,
            "user_id": user_id,
            "original_event": message,
            "event_type": event_details.get("type", "general"),
            "event_date": event_details.get("date", ""),
            "event_time": event_details.get("time", ""),
            "follow_up_question": follow_up_question,
            "scheduled_time": follow_up_time.isoformat(),
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        # Log exact dates being stored
        logger.info(f"Storing follow-up with exact dates - Event: {event_details.get('date', 'N/A')} {event_details.get('time', 'N/A')} → Follow-up: {follow_up_time.isoformat()}")
        
        # Save follow-up to database
        await cosmos_service.save_document("follow_ups", follow_up_data, user_id)
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "follow_up_id": follow_up_id,
                "event_type": event_details.get("type", "general"),
                "event_date": event_details.get("date", ""),
                "event_time": event_details.get("time", ""),
                "scheduled_time": follow_up_time.isoformat(),
                "follow_up_question": follow_up_question
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error creating follow-up from event: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to create follow-up: {e}"}),
            status_code=500,
            mimetype="application/json"
        )

async def parse_event_message(message: str) -> Dict[str, Any]:
    """
    Parse event message to extract event details
    """
    try:
        message_lower = message.lower()
        
        # Extract event type
        event_type = "general"
        if any(word in message_lower for word in ["appointment", "doctor", "dentist", "medical"]):
            event_type = "medical"
        elif any(word in message_lower for word in ["meeting", "conference", "interview"]):
            event_type = "meeting"
        elif any(word in message_lower for word in ["lunch", "dinner", "coffee"]):
            event_type = "social"
        
        # Extract date/time information
        event_date = ""
        event_time = ""
        
        # Check for specific dates
        if "today" in message_lower:
            event_date = datetime.now().strftime('%Y-%m-%d')
        elif "tomorrow" in message_lower:
            tomorrow = datetime.now() + timedelta(days=1)
            event_date = tomorrow.strftime('%Y-%m-%d')
        elif "next week" in message_lower:
            next_week = datetime.now() + timedelta(weeks=1)
            event_date = next_week.strftime('%Y-%m-%d')
        elif "in a week" in message_lower or "a week from now" in message_lower:
            next_week = datetime.now() + timedelta(weeks=1)
            event_date = next_week.strftime('%Y-%m-%d')
        elif "in 2 weeks" in message_lower or "two weeks" in message_lower:
            two_weeks = datetime.now() + timedelta(weeks=2)
            event_date = two_weeks.strftime('%Y-%m-%d')
        elif "in 3 weeks" in message_lower or "three weeks" in message_lower:
            three_weeks = datetime.now() + timedelta(weeks=3)
            event_date = three_weeks.strftime('%Y-%m-%d')
        elif "next month" in message_lower:
            next_month = datetime.now() + timedelta(days=30)
            event_date = next_month.strftime('%Y-%m-%d')
        elif "in a month" in message_lower:
            next_month = datetime.now() + timedelta(days=30)
            event_date = next_month.strftime('%Y-%m-%d')
        elif "in 2 days" in message_lower or "day after tomorrow" in message_lower:
            day_after_tomorrow = datetime.now() + timedelta(days=2)
            event_date = day_after_tomorrow.strftime('%Y-%m-%d')
        elif "in 3 days" in message_lower:
            three_days = datetime.now() + timedelta(days=3)
            event_date = three_days.strftime('%Y-%m-%d')
        elif "in 4 days" in message_lower:
            four_days = datetime.now() + timedelta(days=4)
            event_date = four_days.strftime('%Y-%m-%d')
        elif "in 5 days" in message_lower:
            five_days = datetime.now() + timedelta(days=5)
            event_date = five_days.strftime('%Y-%m-%d')
        elif "in 6 days" in message_lower:
            six_days = datetime.now() + timedelta(days=6)
            event_date = six_days.strftime('%Y-%m-%d')
        
        # Check for specific times
        import re
        time_match = re.search(r'at (\d{1,2}):?(\d{0,2})\s*(am|pm)?', message_lower)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            ampm = time_match.group(3)
            
            # Convert to 24-hour format
            if ampm == 'pm' and hour != 12:
                hour += 12
            elif ampm == 'am' and hour == 12:
                hour = 0
            
            event_time = f"{hour:02d}:{minute:02d}"
        
        return {
            "type": event_type,
            "date": event_date,
            "time": event_time,
            "original_message": message
        }
        
    except Exception as e:
        logger.error(f"Error parsing event message: {e}")
        return None

def calculate_follow_up_time(event_details: Dict[str, Any]) -> datetime:
    """
    Calculate when to send the follow-up (24 hours AFTER the actual event date)
    """
    try:
        event_date = event_details.get("date", "")
        event_time = event_details.get("time", "")
        
        if event_date:
            # Parse the actual event date
            try:
                # Parse event date (YYYY-MM-DD format)
                event_datetime = datetime.strptime(event_date, '%Y-%m-%d')
                
                # If event time is specified, use it; otherwise default to 9 AM
                if event_time:
                    try:
                        # Parse event time (HH:MM format)
                        time_parts = event_time.split(':')
                        hour = int(time_parts[0])
                        minute = int(time_parts[1]) if len(time_parts) > 1 else 0
                        event_datetime = event_datetime.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    except:
                        # If time parsing fails, default to 9 AM
                        event_datetime = event_datetime.replace(hour=9, minute=0, second=0, microsecond=0)
                else:
                    # No specific time, default to 9 AM
                    event_datetime = event_datetime.replace(hour=9, minute=0, second=0, microsecond=0)
                
                # Calculate follow-up time: 24 hours after the event
                follow_up_time = event_datetime + timedelta(days=1)
                
                # If the event is in the past, schedule follow-up for tomorrow at 10 AM
                if event_datetime < datetime.now():
                    follow_up_time = datetime.now() + timedelta(days=1)
                    follow_up_time = follow_up_time.replace(hour=10, minute=0, second=0, microsecond=0)
                
                logger.info(f"Event: {event_datetime} → Follow-up: {follow_up_time}")
                return follow_up_time
                
            except Exception as parse_error:
                logger.error(f"Error parsing event date '{event_date}': {parse_error}")
                # Fallback to 24 hours from now
                follow_up_time = datetime.now() + timedelta(days=1)
                follow_up_time = follow_up_time.replace(hour=10, minute=0, second=0, microsecond=0)
                return follow_up_time
        else:
            # No specific date - schedule for 24 hours from now
            follow_up_time = datetime.now() + timedelta(days=1)
            follow_up_time = follow_up_time.replace(hour=10, minute=0, second=0, microsecond=0)
            return follow_up_time
        
    except Exception as e:
        logger.error(f"Error calculating follow-up time: {e}")
        # Default fallback
        follow_up_time = datetime.now() + timedelta(days=1)
        follow_up_time = follow_up_time.replace(hour=10, minute=0, second=0, microsecond=0)
        return follow_up_time

def generate_follow_up_question(event_details: Dict[str, Any]) -> str:
    """
    Generate appropriate follow-up question based on event type
    """
    try:
        event_type = event_details.get("type", "general")
        
        if event_type == "medical":
            return "How did your appointment go? I hope everything went well!"
        elif event_type == "meeting":
            return "How did your meeting go? I hope it was productive!"
        elif event_type == "social":
            return "How was your get-together? I hope you had a great time!"
        else:
            return "How did your event go? I hope it went well!"
            
    except Exception as e:
        logger.error(f"Error generating follow-up question: {e}")
        return "How did your event go? I hope it went well!"

async def check_due_follow_ups() -> HttpResponse:
    """
    Check for follow-ups that are due and send notifications.
    This function should be called by a timer trigger.
    """
    try:
        # Get cosmos service
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        # Get all pending follow-ups
        follow_ups = await cosmos_service.get_documents("follow_ups", {"status": "pending"})
        
        current_time = datetime.utcnow()
        due_follow_ups = []
        
        # Get grace period from configuration
        grace_period_minutes = await get_grace_period_config(cosmos_service)
        
        for follow_up in follow_ups:
            scheduled_time = datetime.fromisoformat(follow_up.get("scheduled_time", ""))
            
            # Check if follow-up is due (with configurable grace period)
            grace_time = current_time - timedelta(minutes=grace_period_minutes)
            if scheduled_time <= grace_time:
                due_follow_ups.append(follow_up)
        
        logger.info(f"Found {len(due_follow_ups)} due follow-ups")
        
        # Send notifications for due follow-ups
        sent_count = 0
        for follow_up in due_follow_ups:
            try:
                await send_follow_up_notification(
                    follow_up["user_id"], 
                    follow_up["id"]
                )
                sent_count += 1
            except Exception as e:
                logger.error(f"Failed to send follow-up {follow_up['id']}: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": f"Processed {len(due_follow_ups)} due follow-ups, sent {sent_count} notifications",
                "due_count": len(due_follow_ups),
                "sent_count": sent_count,
                "timestamp": current_time.isoformat()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error checking due follow-ups: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to check follow-ups: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )


async def get_grace_period_config(cosmos_service) -> int:
    """
    Get grace period configuration from database.
    """
    try:
        # Try to get from configuration document
        config = await cosmos_service.get_document("config", "follow_up_timer_config", "system")
        if config and config.get("grace_period_minutes"):
            return config["grace_period_minutes"]
        
        # Default grace period of 60 minutes
        return 60
        
    except Exception as e:
        logger.error(f"Error getting grace period config: {e}")
        return 60

async def send_follow_up_notification(user_id: str, follow_up_id: str) -> HttpResponse:
    """
    Send a follow-up notification to a user.
    """
    try:
        # Get cosmos service
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            return HttpResponse(
                json.dumps({"error": "Database service unavailable"}),
                status_code=503,
                mimetype="application/json"
            )
        
        # Get the follow-up document
        follow_up = await cosmos_service.get_document("follow_ups", follow_up_id, user_id)
        if not follow_up:
            return HttpResponse(
                json.dumps({"error": "Follow-up not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        # Check if already sent
        if follow_up.get("status") == "sent":
            return HttpResponse(
                json.dumps({"message": "Follow-up already sent"}),
                status_code=200,
                mimetype="application/json"
            )
        
        # Get notification service
        notification_service = service_manager.get_service("notification")
        signalr_service = service_manager.get_service("signalr")
        
        follow_up_question = follow_up.get("follow_up_question", "How did your event go? I hope it went well!")
        
        # Send notification via SignalR (real-time)
        if signalr_service:
            try:
                await signalr_service.send_text_message(user_id, follow_up_question)
                logger.info(f"Follow-up sent via SignalR to user {user_id}")
            except Exception as e:
                logger.warning(f"SignalR notification failed: {e}")
        
        # Send via notification service (push notification)
        if notification_service:
            try:
                await notification_service.send_notification(
                    user_id,
                    "Follow-up Question",
                    follow_up_question
                )
                logger.info(f"Follow-up sent via notification service to user {user_id}")
            except Exception as e:
                logger.warning(f"Notification service failed: {e}")
        
        # Save the follow-up as a chat message
        try:
            await cosmos_service.save_chat_message(user_id, {
                "role": "assistant",
                "content": follow_up_question,
                "type": "text",
                "metadata": {"follow_up_id": follow_up_id, "is_follow_up": True}
            })
            logger.info(f"Follow-up saved as chat message for user {user_id}")
        except Exception as e:
            logger.warning(f"Failed to save follow-up as chat message: {e}")
        
        # Update follow-up status
        try:
            follow_up["status"] = "sent"
            follow_up["sent_at"] = datetime.utcnow().isoformat()
            await cosmos_service.save_document("follow_ups", follow_up, user_id)
            logger.info(f"Follow-up status updated to sent for {follow_up_id}")
        except Exception as e:
            logger.warning(f"Failed to update follow-up status: {e}")
        
        return HttpResponse(
            json.dumps({
                "message": "Follow-up notification sent successfully",
                "follow_up_id": follow_up_id,
                "user_id": user_id,
                "question": follow_up_question
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error sending follow-up notification: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to send follow-up: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )
