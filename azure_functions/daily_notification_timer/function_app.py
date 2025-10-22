import json
import logging
import asyncio
from datetime import datetime, time, timedelta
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
    Timer function that runs every hour to check for daily notifications.
    Sends good morning notifications at 10 AM and good evening notifications at 5 PM.
    """
    try:
        utc_timestamp = datetime.utcnow().replace(tzinfo=None).isoformat()
        
        if mytimer.past_due:
            logger.info('The timer is past due!')
        
        logger.info(f'Daily notification timer function executed at {utc_timestamp}')
        
        # Get services
        cosmos_service = service_manager.get_service("cosmos") if service_manager else None
        notification_service = service_manager.get_service("notification") if service_manager else None
        openai_service = service_manager.get_service("openai") if service_manager else None
        
        if not cosmos_service:
            logger.error("Cosmos service not available")
            return
        
        # Get current time
        current_time = datetime.now()
        current_hour = current_time.hour
        
        # Check if it's time for daily notifications
        if current_hour == 10:  # 10 AM - Good Morning
            # First, transfer yesterday's events to today's category
            await transfer_events_to_today(cosmos_service)
            # Then send personalized morning notifications
            await send_daily_notifications("morning", cosmos_service, notification_service, openai_service)
        elif current_hour == 17:  # 5 PM - Good Evening
            # Send personalized evening notifications using today's activities
            await send_daily_notifications("evening", cosmos_service, notification_service, openai_service)
        else:
            logger.info(f"No daily notifications scheduled for hour {current_hour}")
        
    except Exception as e:
        logger.error(f"Error in daily notification timer function: {e}")

async def transfer_events_to_today(cosmos_service) -> None:
    """
    Transfer yesterday's events to today's category for all users
    """
    try:
        logger.info("Starting daily knowledge transfer: events -> today")
        
        # Get all users
        users = await cosmos_service.get_all_users(limit=1000)
        logger.info(f"Processing knowledge transfer for {len(users)} users")
        
        transferred_count = 0
        
        for user in users:
            try:
                user_id = user.get("id")
                if not user_id:
                    continue
                
                # Get user's knowledge file
                knowledge_data = await cosmos_service.load_knowledge_file(user_id)
                if not knowledge_data:
                    continue
                
                # Get yesterday's events
                events_content = knowledge_data.get("events", "")
                if not events_content or events_content.strip() == "":
                    continue
                
                # Clear today's category and move events there
                knowledge_data["today"] = events_content
                knowledge_data["today_last_updated"] = datetime.now().isoformat()
                
                # Clear events for new day
                knowledge_data["events"] = ""
                knowledge_data["events_last_updated"] = datetime.now().isoformat()
                
                # Save updated knowledge file
                await cosmos_service.save_knowledge_file(user_id, knowledge_data)
                transferred_count += 1
                
                logger.info(f"Transferred events to today for user {user_id}")
                
            except Exception as e:
                logger.error(f"Failed to transfer events for user {user.get('id', 'unknown')}: {e}")
        
        logger.info(f"Daily knowledge transfer completed: {transferred_count} users processed")
        
    except Exception as e:
        logger.error(f"Error in daily knowledge transfer: {e}")

async def send_daily_notifications(time_type: str, cosmos_service, notification_service, openai_service) -> None:
    """
    Send daily notifications to all active users
    """
    try:
        logger.info(f"Starting {time_type} notification process")
        
        # Get all active users
        users = await cosmos_service.get_all_users(limit=1000)
        logger.info(f"Found {len(users)} users for {time_type} notifications")
        
        sent_count = 0
        failed_count = 0
        
        for user in users:
            try:
                user_id = user.get("id")
                if not user_id:
                    continue
                
                # Check if user has notifications enabled
                user_preferences = user.get("preferences", {})
                if not user_preferences.get("notifications_enabled", True):
                    logger.info(f"Skipping user {user_id} - notifications disabled")
                    continue
                
                # Generate personalized notification
                notification = await generate_personalized_notification(
                    user_id, user, time_type, cosmos_service, openai_service
                )
                
                if notification:
                    # Store notification in database
                    await cosmos_service.save_notification(user_id, notification)
                    
                    # Send notification via notification service
                    if notification_service:
                        success = await notification_service.send_daily_reminder(
                            user_id, time_type, notification.get("title"), notification.get("message")
                        )
                        if success:
                            sent_count += 1
                            logger.info(f"Sent {time_type} notification to user {user_id}")
                        else:
                            failed_count += 1
                            logger.warning(f"Failed to send {time_type} notification to user {user_id}")
                    else:
                        # Store notification even if service unavailable
                        sent_count += 1
                        logger.info(f"Stored {time_type} notification for user {user_id} (service unavailable)")
                
            except Exception as e:
                failed_count += 1
                logger.error(f"Failed to process {time_type} notification for user {user.get('id', 'unknown')}: {e}")
        
        logger.info(f"{time_type.capitalize()} notification process completed: {sent_count} sent, {failed_count} failed")
        
    except Exception as e:
        logger.error(f"Error sending {time_type} notifications: {e}")

async def generate_personalized_notification(user_id: str, user_data: dict, time_type: str, cosmos_service, openai_service) -> dict:
    """
    Generate personalized notification message using AI and user context
    """
    try:
        # Get user context
        user_name = user_data.get("name", "there")
        knowledge_context = await get_user_knowledge_context(user_id, cosmos_service)
        
        # Create base notification
        notification = {
            "id": f"daily_{time_type}_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "user_id": user_id,
            "type": "daily_reminder",
            "time_type": time_type,
            "status": "sent",
            "created_at": datetime.now().isoformat(),
            "sent_at": datetime.now().isoformat(),
            "priority": "normal"
        }
        
        # Generate personalized message using AI
        if openai_service and knowledge_context:
            personalized_message = await generate_ai_personalized_message(
                user_name, time_type, knowledge_context, openai_service
            )
            notification["title"] = personalized_message.get("title", f"Good {time_type.capitalize()}")
            notification["message"] = personalized_message.get("message", f"Good {time_type}! How are you doing?")
        else:
            # Fallback to default messages
            if time_type == "morning":
                notification["title"] = "Good Morning"
                notification["message"] = f"Good morning {user_name}! How are you feeling today?"
            else:  # evening
                notification["title"] = "Good Evening"
                notification["message"] = f"Good evening {user_name}! How was your day?"
        
        return notification
        
    except Exception as e:
        logger.error(f"Error generating personalized notification for user {user_id}: {e}")
        return None

async def get_user_knowledge_context(user_id: str, cosmos_service) -> str:
    """
    Get user's knowledge context for personalization, prioritizing today's activities
    """
    try:
        # Get user's knowledge file
        knowledge_data = await cosmos_service.load_knowledge_file(user_id)
        if not knowledge_data:
            return ""
        
        context_parts = []
        
        # Prioritize today's activities for morning greetings
        today_content = knowledge_data.get("today", "")
        if today_content and today_content.strip():
            context_parts.append(f"Today's activities: {today_content}")
        
        # Add personal information
        personal_content = knowledge_data.get("personal", "")
        if personal_content and personal_content.strip():
            context_parts.append(f"Personal info: {personal_content}")
        
        # Add recent events
        events_content = knowledge_data.get("events", "")
        if events_content and events_content.strip():
            context_parts.append(f"Recent events: {events_content}")
        
        # Add current concerns
        concerns_content = knowledge_data.get("current_concerns", "")
        if concerns_content and concerns_content.strip():
            context_parts.append(f"Current concerns: {concerns_content}")
        
        if context_parts:
            return "\n".join(context_parts)
        
        # Fallback to user data
        user_data = await cosmos_service.get_user(user_id)
        if user_data:
            fallback_parts = []
            if user_data.get("name"):
                fallback_parts.append(f"User's name: {user_data['name']}")
            if user_data.get("onboardingResponses"):
                fallback_parts.append(f"User preferences: {user_data['onboardingResponses']}")
            return "\n".join(fallback_parts) if fallback_parts else ""
        
        return ""
        
    except Exception as e:
        logger.error(f"Error getting knowledge context for user {user_id}: {e}")
        return ""

async def generate_ai_personalized_message(user_name: str, time_type: str, knowledge_context: str, openai_service) -> dict:
    """
    Generate personalized message using AI
    """
    try:
        time_greeting = "Good morning" if time_type == "morning" else "Good evening"
        
        prompt = f"""You are Abide, a helpful AI assistant. Generate a personalized {time_type} notification message.

User Context:
Name: {user_name}
Knowledge: {knowledge_context}

Create a warm, personalized {time_type} message that:
- Uses the user's name naturally
- References their TODAY'S activities if available (this is most important for both morning and evening greetings)
- References their preferences or recent activities if relevant
- Is encouraging and supportive
- Is concise (under 100 characters for the message)
- Feels personal and caring
- For morning messages, focus on their planned activities for today
- For evening messages, ask about how their day went and reference what they planned to do today

Return a JSON response with:
- "title": Short title (under 30 characters)
- "message": Personalized message (under 100 characters)

Example formats:
Morning: {{"title": "Good Morning, John!", "message": "Ready to tackle your hiking plans today?"}}
Evening: {{"title": "Good Evening, John!", "message": "How did your hiking go today?"}}

Personalized {time_type} message:"""

        messages = [{"role": "user", "content": prompt}]
        response = await openai_service.generate_chat_response(messages, max_tokens=150)
        
        # Try to parse JSON response
        try:
            import re
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                parsed = json.loads(json_str)
                return {
                    "title": parsed.get("title", f"{time_greeting}, {user_name}!"),
                    "message": parsed.get("message", f"{time_greeting}! How are you doing?")
                }
        except:
            pass
        
        # Fallback if JSON parsing fails
        return {
            "title": f"{time_greeting}, {user_name}!",
            "message": f"{time_greeting}! How are you doing today?"
        }
        
    except Exception as e:
        logger.error(f"Error generating AI personalized message: {e}")
        return {
            "title": f"Good {time_type.capitalize()}",
            "message": f"Good {time_type}! How are you doing?"
        }
