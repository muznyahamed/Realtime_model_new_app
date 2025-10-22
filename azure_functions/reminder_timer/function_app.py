import json
import logging
import asyncio
from datetime import datetime, timedelta
import azure.functions as func
from azure.functions import TimerRequest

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

async def main(mytimer: TimerRequest) -> None:
    """
    Timer function that runs every minute to check for due reminders and send notifications.
    """
    try:
        utc_timestamp = datetime.utcnow().replace(tzinfo=None).isoformat()
        
        if mytimer.past_due:
            logger.info('The timer is past due!')
        
        logger.info(f'Reminder timer function executed at {utc_timestamp}')
        
        # Get services
        cosmos_service = service_manager.get_service("cosmos") if service_manager else None
        notification_service = service_manager.get_service("notification") if service_manager else None
        
        if not cosmos_service:
            logger.error("Cosmos service not available")
            return
        
        # Check for due reminders
        await check_and_send_due_reminders(cosmos_service, notification_service)
        
    except Exception as e:
        logger.error(f"Error in reminder timer function: {e}")

async def check_and_send_due_reminders(cosmos_service, notification_service) -> None:
    """
    Check for reminders that are due and send notifications
    """
    try:
        logger.info("Checking for due reminders...")
        
        # Query for active reminders
        current_time = datetime.now()
        current_date = current_time.strftime('%Y-%m-%d')
        current_hour = current_time.hour
        current_minute = current_time.minute
        
        # Get all active reminders
        query = "SELECT * FROM c WHERE c.status = 'active'"
        
        try:
            reminders_container = cosmos_service.client.get_database_client("abide").get_container_client("reminders")
            reminders = list(reminders_container.query_items(query=query, enable_cross_partition_query=True))
            logger.info(f"Found {len(reminders)} active reminders to check")
        except Exception as e:
            logger.error(f"Error querying reminders: {e}")
            return
        
        sent_count = 0
        skipped_count = 0
        
        for reminder in reminders:
            try:
                reminder_id = reminder.get("id")
                user_id = reminder.get("user_id")
                title = reminder.get("title", "Reminder")
                reminder_time = reminder.get("time", "")
                reminder_date = reminder.get("date", "")
                is_daily = reminder.get("isDaily", False)
                
                # Check if this reminder is due
                is_due = False
                
                if is_daily:
                    # Daily reminder - check only time
                    is_due = is_time_match(reminder_time, current_hour, current_minute)
                else:
                    # One-time reminder - check date and time
                    if reminder_date == current_date:
                        is_due = is_time_match(reminder_time, current_hour, current_minute)
                
                if is_due:
                    logger.info(f"Reminder {reminder_id} is due! Sending notification...")
                    
                    # Create notification
                    notification = {
                        "id": f"{user_id}_{datetime.now().timestamp()}",
                        "user_id": user_id,
                        "title": title,
                        "message": f"Reminder: {title}",
                        "type": "reminder",
                        "priority": "high",
                        "status": "sent",
                        "reminder_id": reminder_id,
                        "created_at": datetime.now().isoformat(),
                        "sent_at": datetime.now().isoformat()
                    }
                    
                    # Save notification to Cosmos DB
                    await cosmos_service.save_notification(user_id, notification)
                    
                    # Send push notification if service available
                    if notification_service:
                        try:
                            await notification_service.send_reminder_notification(
                                user_id, title, f"Reminder: {title}"
                            )
                        except Exception as e:
                            logger.warning(f"Failed to send push notification: {e}")
                    
                    # Mark one-time reminder as completed
                    if not is_daily:
                        reminder["status"] = "completed"
                        reminder["completed_at"] = datetime.now().isoformat()
                        reminders_container.replace_item(item=reminder["id"], body=reminder)
                        logger.info(f"Marked reminder {reminder_id} as completed")
                    
                    sent_count += 1
                else:
                    skipped_count += 1
                    
            except Exception as e:
                logger.error(f"Error processing reminder {reminder.get('id', 'unknown')}: {e}")
        
        logger.info(f"Reminder timer completed: {sent_count} notifications sent, {skipped_count} reminders not yet due")
        
    except Exception as e:
        logger.error(f"Error checking due reminders: {e}")

def is_time_match(reminder_time: str, current_hour: int, current_minute: int) -> bool:
    """
    Check if reminder time matches current time (within 1 minute window)
    """
    try:
        # Parse reminder time (e.g., "3 PM", "3:30 PM", "15:00")
        reminder_time = reminder_time.strip()
        
        # Handle 12-hour format (e.g., "3 PM", "3:30 PM")
        if "AM" in reminder_time.upper() or "PM" in reminder_time.upper():
            # Parse 12-hour format
            time_part = reminder_time.upper().replace("AM", "").replace("PM", "").strip()
            is_pm = "PM" in reminder_time.upper()
            
            if ":" in time_part:
                hour, minute = map(int, time_part.split(":"))
            else:
                hour = int(time_part)
                minute = 0
            
            # Convert to 24-hour
            if is_pm and hour != 12:
                hour += 12
            elif not is_pm and hour == 12:
                hour = 0
        else:
            # Handle 24-hour format
            if ":" in reminder_time:
                hour, minute = map(int, reminder_time.split(":"))
            else:
                hour = int(reminder_time)
                minute = 0
        
        # Check if current time matches (within 1 minute window)
        return hour == current_hour and abs(minute - current_minute) <= 1
        
    except Exception as e:
        logger.error(f"Error parsing reminder time '{reminder_time}': {e}")
        return False

