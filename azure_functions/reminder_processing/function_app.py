import json
import logging
import re
from typing import Dict, Any
from datetime import datetime, timedelta
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse
from azure.cosmos import CosmosClient
import os

logger = logging.getLogger(__name__)

# Initialize Cosmos DB client
COSMOS_ENDPOINT = os.environ.get("COSMOS_DB_ENDPOINT")
COSMOS_KEY = os.environ.get("COSMOS_DB_KEY")
DATABASE_NAME = "abide"
REMINDERS_CONTAINER = "reminders"

cosmos_client = None
reminders_container = None

try:
    if COSMOS_ENDPOINT and COSMOS_KEY:
        cosmos_client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
        database = cosmos_client.get_database_client(DATABASE_NAME)
        reminders_container = database.get_container_client(REMINDERS_CONTAINER)
        logger.info("Cosmos DB client initialized successfully for reminders")
    else:
        logger.warning("Cosmos DB credentials not found in environment")
except Exception as e:
    logger.error(f"Failed to initialize Cosmos DB client: {e}")

def parse_date_response(message: str, user_timezone: str = "America/New_York") -> str:
    """
    Parse date responses and return exact date (YYYY-MM-DD format)
    """
    message_lower = message.lower().strip()
    
    # Use user's timezone for accurate date calculation
    try:
        import pytz
        user_tz = pytz.timezone(user_timezone)
        now = datetime.now(user_tz)
    except ImportError:
        # Fallback to UTC if pytz not available
        now = datetime.utcnow()
    
    # Today
    if any(word in message_lower for word in ['today', 'now']):
        return now.strftime('%Y-%m-%d')
    
    # Tomorrow
    if any(word in message_lower for word in ['tomorrow', 'next day']):
        tomorrow = now + timedelta(days=1)
        return tomorrow.strftime('%Y-%m-%d')
    
    # Next week
    if any(word in message_lower for word in ['next week', 'in a week']):
        next_week = now + timedelta(weeks=1)
        return next_week.strftime('%Y-%m-%d')
    
    # Next month
    if any(word in message_lower for word in ['next month', 'in a month']):
        # Add approximately 30 days
        next_month = now + timedelta(days=30)
        return next_month.strftime('%Y-%m-%d')
    
    # Specific days of the week
    days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    day_mapping = {
        'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
        'friday': 4, 'saturday': 5, 'sunday': 6
    }
    
    for day in days:
        if f'next {day}' in message_lower:
            target_day = day_mapping[day]
            current_day = now.weekday()
            
            # Calculate days until next occurrence of that day
            days_ahead = target_day - current_day
            if days_ahead <= 0:  # Target day already passed this week
                days_ahead += 7
            
            next_occurrence = now + timedelta(days=days_ahead)
            return next_occurrence.strftime('%Y-%m-%d')
        elif day in message_lower and 'next' in message_lower:
            target_day = day_mapping[day]
            current_day = now.weekday()
            
            # Calculate days until next occurrence of that day
            days_ahead = target_day - current_day
            if days_ahead <= 0:  # Target day already passed this week
                days_ahead += 7
            
            next_occurrence = now + timedelta(days=days_ahead)
            return next_occurrence.strftime('%Y-%m-%d')
    
    # Default to today if no pattern matches
    return now.strftime('%Y-%m-%d')

def parse_reminder_smart(message: str, user_timezone: str = "America/New_York") -> Dict[str, Any]:
    """
    Smart reminder parsing without AI - uses pattern matching and logic.
    Returns: dict with type, task, time, date, isDaily
    """
    try:
        message_lower = message.lower()
        
        # Extract task from message - handle both "remind me to" and "remind me" patterns
        if "remind me to" in message_lower:
            # Find the position and split case-insensitively
            pos = message_lower.find("remind me to")
            task = message[pos + len("remind me to"):].strip()
        elif "remind me" in message_lower:
            # Find the position and split case-insensitively
            pos = message_lower.find("remind me")
            task = message[pos + len("remind me"):].strip()
        else:
            task = message.strip()
        
        if not task:
            task = "task"  # Default if no task found
        
        # Clean up task by removing time/date patterns (be more specific)
        task = re.sub(r'\s+(in \d+|at \d+|tomorrow|next \w+|today|daily|every day|everyday).*$', '', task, flags=re.IGNORECASE).strip()
        if not task:
            task = "task"  # Default if no task found after cleaning
        
        # Initialize reminder data
        reminder_data = {
            "type": "success",
            "task": task,
            "time": "",
            "date": "today",
            "isDaily": False
        }
        
        # Check for daily reminders
        if any(word in message_lower for word in ["daily", "every day", "everyday"]):
            reminder_data["isDaily"] = True
        
        # Check for "in X minutes" pattern
        minutes_match = re.search(r'in (\d+) minutes?', message_lower)
        if minutes_match:
            minutes = int(minutes_match.group(1))
            now = datetime.now()
            exact_time = now + timedelta(minutes=minutes)
            reminder_data["time"] = exact_time.strftime("%I:%M %p").lstrip('0')
            reminder_data["date"] = exact_time.strftime('%Y-%m-%d')  # Exact date
            logger.info(f"Smart parsing: Found 'in {minutes} minutes' → {reminder_data['time']} on {reminder_data['date']}")
            return reminder_data
        
        # Check for "in X hours" pattern
        hours_match = re.search(r'in (\d+) hours?', message_lower)
        if hours_match:
            hours = int(hours_match.group(1))
            now = datetime.now()
            exact_time = now + timedelta(hours=hours)
            reminder_data["time"] = exact_time.strftime("%I:%M %p").lstrip('0')
            reminder_data["date"] = exact_time.strftime('%Y-%m-%d')  # Exact date
            logger.info(f"Smart parsing: Found 'in {hours} hours' → {reminder_data['time']} on {reminder_data['date']}")
            return reminder_data
        
        # Check for "at X time" pattern
        if re.search(r'at \d+', message_lower):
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
                
                # Format time properly
                if minute > 0:
                    display_hour = hour if hour <= 12 else hour - 12
                    if display_hour == 0:
                        display_hour = 12
                    reminder_data["time"] = f"{display_hour}:{minute:02d} {'PM' if hour >= 12 else 'AM'}"
                else:
                    display_hour = hour if hour <= 12 else hour - 12
                    if display_hour == 0:
                        display_hour = 12
                    reminder_data["time"] = f"{display_hour} {'PM' if hour >= 12 else 'AM'}"
                reminder_data["date"] = parse_date_response(message, user_timezone)  # This now returns exact date
                logger.info(f"Smart parsing: Found 'at {time_match.group(1)}:{time_match.group(2) or '00'} {ampm or ''}' → {reminder_data['time']} on {reminder_data['date']}")
                return reminder_data
        
        # If no time pattern found, ask user for clarification
        reminder_data["type"] = "ask_for_time"
        reminder_data["message"] = f"I'd be happy to remind you to {task}! When would you like me to remind you? Please specify the time and date (e.g., 'at 3pm today', 'tomorrow at 9am', 'next Monday at 2pm')."
        reminder_data["task"] = task
        reminder_data["time"] = ""
        reminder_data["date"] = ""
        logger.info(f"Smart parsing: No time pattern found, asking user for clarification")
        return reminder_data
        
    except Exception as e:
        logger.error(f"Error in smart reminder parsing: {e}")
        # Fallback to asking for clarification
        return {
            "type": "ask_for_time",
            "message": "I'd be happy to set a reminder for you! When would you like me to remind you? Please specify the time and date.",
            "task": "task",
            "time": "",
            "date": "",
            "isDaily": False
        }

async def parse_reminder_smart_endpoint(user_id: str, req_body: Dict[str, Any]) -> HttpResponse:
    """
    Smart reminder parsing endpoint - called by chat processing
    """
    try:
        message = req_body.get("message", "")
        if not message:
            return HttpResponse(
                json.dumps({"error": "message is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Use smart parsing with user timezone
        user_timezone = req_body.get("timezone", "America/New_York")
        reminder_data = parse_reminder_smart(message, user_timezone)
        
        # If parsing was successful and we have time/date, save the reminder
        if reminder_data.get("type") == "success" and reminder_data.get("time"):
            reminder_id = await save_reminder_to_cosmos(user_id, reminder_data)
            reminder_data["reminder_id"] = reminder_id
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "reminder_data": reminder_data
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error in smart reminder parsing endpoint: {e}")
        return HttpResponse(
            json.dumps({
                "success": False,
                "error": str(e)
            }),
            status_code=500,
            mimetype="application/json"
        )

async def save_reminder_to_cosmos(user_id: str, reminder_data: Dict[str, Any]) -> str:
    """
    Save reminder to Cosmos DB
    """
    try:
        if not reminders_container:
            logger.error("Reminders container not available")
            return f"reminder_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        reminder_id = f"reminder_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        reminder_doc = {
            "id": reminder_id,
            "user_id": user_id,
            "title": reminder_data.get("task", ""),
            "time": reminder_data.get("time", ""),
            "date": reminder_data.get("date", datetime.now().strftime('%Y-%m-%d')),  # Use exact date
            "isDaily": reminder_data.get("isDaily", False),
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "status": "active",
            "source": "chat"
        }
        
        # Save to Cosmos DB
        reminders_container.upsert_item(reminder_doc)
        logger.info(f"Reminder saved: {reminder_id}")
        return reminder_id
        
    except Exception as e:
        logger.error(f"Error saving reminder: {e}")
        return f"reminder_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

async def create_reminder(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Create a new reminder in Cosmos DB
    """
    try:
        if not reminders_container:
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Extract reminder data
        title = request_data.get("title", "")
        time = request_data.get("time", "")
        date = request_data.get("date", "today")
        is_daily = request_data.get("isDaily", False)
        
        if not title or not time:
            return HttpResponse(
                json.dumps({"error": "title and time are required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Create reminder document
        reminder_id = f"reminder_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        reminder_doc = {
            "id": reminder_id,
            "user_id": user_id,
            "title": title,
            "time": time,
            "date": date,
            "isDaily": is_daily,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "status": "active"
        }
        
        # Save to Cosmos DB
        reminders_container.upsert_item(reminder_doc)
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "reminder_id": reminder_id,
                "message": "Reminder created successfully"
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error creating reminder: {e}")
        return HttpResponse(
            json.dumps({"error": "Failed to create reminder"}),
            status_code=500,
            mimetype="application/json"
        )

async def get_reminders(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Get all reminders for a user
    """
    try:
        if not reminders_container:
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Query reminders for user
        query = "SELECT * FROM c WHERE c.user_id = @user_id ORDER BY c.created_at DESC"
        parameters = [{"name": "@user_id", "value": user_id}]
        
        items = list(reminders_container.query_items(
            query=query,
            parameters=parameters,
            enable_cross_partition_query=True
        ))
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "reminders": items
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting reminders: {e}")
        return HttpResponse(
            json.dumps({"error": "Failed to get reminders"}),
            status_code=500,
            mimetype="application/json"
        )

async def update_reminder(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Update an existing reminder
    """
    try:
        if not reminders_container:
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        reminder_id = request_data.get("reminder_id")
        if not reminder_id:
            return HttpResponse(
                json.dumps({"error": "reminder_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get existing reminder
        try:
            reminder = reminders_container.read_item(item=reminder_id, partition_key=user_id)
        except Exception:
            return HttpResponse(
                json.dumps({"error": "Reminder not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        # Update fields
        if "title" in request_data:
            reminder["title"] = request_data["title"]
        if "time" in request_data:
            reminder["time"] = request_data["time"]
        if "date" in request_data:
            reminder["date"] = request_data["date"]
        if "isDaily" in request_data:
            reminder["isDaily"] = request_data["isDaily"]
        
        reminder["updated_at"] = datetime.utcnow().isoformat()
        
        # Save updated reminder
        reminders_container.upsert_item(reminder)
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "message": "Reminder updated successfully"
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating reminder: {e}")
        return HttpResponse(
            json.dumps({"error": "Failed to update reminder"}),
            status_code=500,
            mimetype="application/json"
        )

async def delete_reminder(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Delete a reminder
    """
    try:
        if not reminders_container:
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        reminder_id = request_data.get("reminder_id")
        if not reminder_id:
            return HttpResponse(
                json.dumps({"error": "reminder_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Delete reminder
        try:
            reminders_container.delete_item(item=reminder_id, partition_key=user_id)
        except Exception:
            return HttpResponse(
                json.dumps({"error": "Reminder not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "message": "Reminder deleted successfully"
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error deleting reminder: {e}")
        return HttpResponse(
            json.dumps({"error": "Failed to delete reminder"}),
            status_code=500,
            mimetype="application/json"
        )

def is_reminder_due(reminder: Dict[str, Any], current_time: datetime) -> bool:
    """
    Check if a reminder is due with proper time parsing
    """
    try:
        reminder_time_str = reminder.get("time", "").strip()
        reminder_date_str = reminder.get("date", "").strip()
        
        # Skip if no time specified
        if not reminder_time_str:
            return False
        
        # Parse the reminder time
        try:
            from datetime import time
            import re
            
            # Extract hour and minute from time string
            time_match = re.search(r'(\d{1,2}):?(\d{0,2})\s*(am|pm)?', reminder_time_str.lower())
            if not time_match:
                return False
            
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            ampm = time_match.group(3)
            
            # Convert to 24-hour format
            if ampm == 'pm' and hour != 12:
                hour += 12
            elif ampm == 'am' and hour == 12:
                hour = 0
            
            reminder_time = time(hour, minute)
            current_time_only = current_time.time()
            current_date_str = current_time.strftime('%Y-%m-%d')
            
            # Check if it's a daily reminder
            if reminder.get("isDaily", False):
                time_diff = (current_time_only.hour * 60 + current_time_only.minute) - (reminder_time.hour * 60 + reminder_time.minute)
                return time_diff >= 0 and time_diff <= 1  # Due if within 1 minute of the time
            
            # Check if the date matches (exact date format)
            if reminder_date_str == current_date_str:
                time_diff = (current_time_only.hour * 60 + current_time_only.minute) - (reminder_time.hour * 60 + reminder_time.minute)
                return time_diff >= 0 and time_diff <= 1  # Due if within 1 minute of the time
            
            return False
            
        except Exception as parse_error:
            logger.error(f"Error parsing reminder time '{reminder_time_str}': {parse_error}")
            return False
        
    except Exception as e:
        logger.error(f"Error checking if reminder is due: {e}")
        return False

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
            
            if action == "parse_reminder":
                # Smart reminder parsing - called by chat processing
                return await parse_reminder_smart_endpoint(user_id, req_body)
            elif action == "create_reminder":
                return await create_reminder(user_id, req_body)
            elif action == "update_reminder":
                return await update_reminder(user_id, req_body)
            elif action == "delete_reminder":
                return await delete_reminder(user_id, req_body)
            elif action == "get_reminders":
                return await get_reminders(user_id, req_body)
            else:
                return HttpResponse(
                    json.dumps({"error": f"Unknown action: {action}"}),
                    status_code=400,
                    mimetype="application/json"
                )
        
        else:
            return HttpResponse(
                json.dumps({"error": f"Method {method} not allowed"}),
                status_code=405,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error in main function: {e}")
        return HttpResponse(
            json.dumps({"error": "Internal server error"}),
            status_code=500,
            mimetype="application/json"
        )