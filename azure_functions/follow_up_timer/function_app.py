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
    Timer function that runs every hour to check for due follow-ups.
    """
    try:
        utc_timestamp = datetime.utcnow().replace(tzinfo=None).isoformat()
        
        if mytimer.past_due:
            logger.info('The timer is past due!')
        
        logger.info(f'Follow-up timer function executed at {utc_timestamp}')
        
        # Get cosmos service
        cosmos_service = service_manager.get_service("cosmos")
        if not cosmos_service:
            logger.error("Cosmos service not available")
            return
        
        # Get all pending follow-ups
        follow_ups = await cosmos_service.get_documents("follow_ups", {"status": "pending"})
        
        current_time = datetime.utcnow()
        due_follow_ups = []
        
        # Get grace period from configuration
        grace_period_minutes = await get_grace_period_config(cosmos_service)
        
        for follow_up in follow_ups:
            scheduled_time_str = follow_up.get("scheduled_time", "")
            scheduled_time = datetime.fromisoformat(scheduled_time_str)
            
            # Log exact date being checked
            logger.info(f"Checking follow-up {follow_up.get('id', 'unknown')} - Scheduled: {scheduled_time_str} → Parsed: {scheduled_time.isoformat()}")
            
            # Check if follow-up is due (with configurable grace period)
            grace_time = current_time - timedelta(minutes=grace_period_minutes)
            if scheduled_time <= grace_time:
                due_follow_ups.append(follow_up)
                logger.info(f"Follow-up {follow_up.get('id', 'unknown')} is due - Event: {follow_up.get('event_date', 'N/A')} {follow_up.get('event_time', 'N/A')}")
        
        logger.info(f"Found {len(due_follow_ups)} due follow-ups")
        
        # Send notifications for due follow-ups
        sent_count = 0
        for follow_up in due_follow_ups:
            try:
                await send_follow_up_notification(
                    follow_up["user_id"], 
                    follow_up["id"],
                    cosmos_service
                )
                sent_count += 1
                logger.info(f"Sent follow-up notification to user {follow_up['user_id']}")
            except Exception as e:
                logger.error(f"Failed to send follow-up {follow_up['id']}: {e}")
        
        logger.info(f"Follow-up timer completed: {sent_count}/{len(due_follow_ups)} notifications sent")
        
    except Exception as e:
        logger.error(f"Error in follow-up timer function: {e}")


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

async def send_follow_up_notification(user_id: str, follow_up_id: str, cosmos_service) -> None:
    """
    Send a follow-up notification to a user.
    """
    try:
        # Get the follow-up document
        follow_up = await cosmos_service.get_document("follow_ups", follow_up_id, user_id)
        if not follow_up:
            logger.error(f"Follow-up {follow_up_id} not found")
            return
        
        # Check if already sent
        if follow_up.get("status") == "sent":
            logger.info(f"Follow-up {follow_up_id} already sent")
            return
        
        # Get notification services
        signalr_service = service_manager.get_service("signalr")
        notification_service = service_manager.get_service("notification")
        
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
        
    except Exception as e:
        logger.error(f"Error sending follow-up notification: {e}")
