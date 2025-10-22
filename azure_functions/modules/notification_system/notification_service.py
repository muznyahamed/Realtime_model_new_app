"""
Notification Service - Push notification management functionality
Handles scheduling, sending, and managing notifications
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, time
import asyncio

from ..reminder_system.reminder_model import ReminderItem
from ..engagement_system.engagement_model import TemplateItem

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Notification Service - Push notification management class
    Handles notification scheduling, sending, and management
    """
    
    def __init__(self, firebase_service=None):
        self.firebase_service = firebase_service
        self.scheduled_notifications: Dict[str, datetime] = {}
    
    async def request_permission(self, user_id: str) -> bool:
        """
        Request notification permission
        """
        try:
            # In a real implementation, this would integrate with push notification services
            logger.info(f"Notification permission requested for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to request notification permission: {e}")
            return False
    
    async def schedule_daily_update(self, user_id: str) -> bool:
        """
        Schedule daily update notification
        """
        try:
            # Schedule morning and evening notifications
            morning_time = time(10, 0)  # 10:00 AM
            evening_time = time(17, 0)  # 5:00 PM
            
            await self._schedule_notification(
                user_id, 
                "daily_morning", 
                "Good morning! How are you feeling today?",
                morning_time
            )
            
            await self._schedule_notification(
                user_id, 
                "daily_evening", 
                "Good evening! How was your day?",
                evening_time
            )
            
            logger.info(f"Daily updates scheduled for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule daily update: {e}")
            return False
    
    async def schedule_reminder_notification(
        self, 
        user_id: str, 
        reminder: ReminderItem
    ) -> bool:
        """
        Schedule notification for a reminder
        """
        try:
            notification_id = f"reminder_{reminder.id}"
            message = f"Reminder: {reminder.title}"
            
            # Schedule notification for reminder time
            await self._schedule_notification(
                user_id,
                notification_id,
                message,
                reminder.time,
                reminder.date
            )
            
            logger.info(f"Reminder notification scheduled for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule reminder notification: {e}")
            return False
    
    async def schedule_engagement_notification(
        self, 
        user_id: str, 
        template: TemplateItem,
        scheduled_time: time
    ) -> bool:
        """
        Schedule engagement notification
        """
        try:
            notification_id = f"engagement_{template.id}"
            
            await self._schedule_notification(
                user_id,
                notification_id,
                template.message,
                scheduled_time
            )
            
            logger.info(f"Engagement notification scheduled for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule engagement notification: {e}")
            return False
    
    async def _schedule_notification(
        self, 
        user_id: str, 
        notification_id: str, 
        message: str, 
        scheduled_time: time,
        scheduled_date: Optional[datetime] = None
    ) -> bool:
        """
        Schedule a notification
        """
        try:
            # Calculate next occurrence
            now = datetime.now()
            if scheduled_date:
                scheduled_datetime = datetime.combine(scheduled_date, scheduled_time)
            else:
                scheduled_datetime = datetime.combine(now.date(), scheduled_time)
                
                # If time has passed today, schedule for tomorrow
                if scheduled_datetime <= now:
                    scheduled_datetime = scheduled_datetime.replace(day=scheduled_datetime.day + 1)
            
            # Store notification in database
            notification_data = {
                "user_id": user_id,
                "notification_id": notification_id,
                "message": message,
                "scheduled_time": scheduled_datetime.isoformat(),
                "created_at": now.isoformat(),
                "status": "scheduled"
            }
            
            # In a real implementation, this would integrate with Azure Notification Hubs
            # or Firebase Cloud Messaging
            self.scheduled_notifications[notification_id] = scheduled_datetime
            
            logger.info(f"Notification {notification_id} scheduled for {scheduled_datetime}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule notification: {e}")
            return False
    
    async def send_immediate_notification(
        self, 
        user_id: str, 
        title: str, 
        message: str,
        data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Send immediate notification
        """
        try:
            notification_data = {
                "user_id": user_id,
                "title": title,
                "message": message,
                "data": data or {},
                "sent_at": datetime.now().isoformat(),
                "status": "sent"
            }
            
            # In a real implementation, this would send via push notification service
            logger.info(f"Immediate notification sent to user {user_id}: {title}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send immediate notification: {e}")
            return False
    
    async def cancel_notification(self, notification_id: str) -> bool:
        """
        Cancel a scheduled notification
        """
        try:
            if notification_id in self.scheduled_notifications:
                del self.scheduled_notifications[notification_id]
                logger.info(f"Notification {notification_id} cancelled")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to cancel notification: {e}")
            return False
    
    async def clear_user_notifications(self, user_id: str) -> bool:
        """
        Clear all notifications for a user
        """
        try:
            # Remove all notifications for this user
            notifications_to_remove = [
                nid for nid in self.scheduled_notifications.keys() 
                if nid.startswith(f"user_{user_id}_")
            ]
            
            for notification_id in notifications_to_remove:
                del self.scheduled_notifications[notification_id]
            
            logger.info(f"Cleared {len(notifications_to_remove)} notifications for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to clear user notifications: {e}")
            return False
    
    async def get_pending_notifications(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get pending notifications for a user
        """
        try:
            pending = []
            now = datetime.now()
            
            for notification_id, scheduled_time in self.scheduled_notifications.items():
                if notification_id.startswith(f"user_{user_id}_") and scheduled_time > now:
                    pending.append({
                        "notification_id": notification_id,
                        "scheduled_time": scheduled_time.isoformat(),
                        "time_until": (scheduled_time - now).total_seconds()
                    })
            
            return pending
            
        except Exception as e:
            logger.error(f"Failed to get pending notifications: {e}")
            return []
    
    async def handle_notification_tap(
        self, 
        user_id: str, 
        notification_id: str, 
        user_info: Dict[str, Any]
    ) -> bool:
        """
        Handle notification tap
        """
        try:
            # Process notification tap based on type
            if notification_id.startswith("reminder_"):
                reminder_id = notification_id.replace("reminder_", "")
                # Handle reminder notification tap
                logger.info(f"Reminder notification tapped: {reminder_id}")
                
            elif notification_id.startswith("engagement_"):
                template_id = notification_id.replace("engagement_", "")
                # Handle engagement notification tap
                logger.info(f"Engagement notification tapped: {template_id}")
                
            elif notification_id == "daily_morning":
                # Handle daily morning notification tap
                logger.info("Daily morning notification tapped")
                
            elif notification_id == "daily_evening":
                # Handle daily evening notification tapped
                logger.info("Daily evening notification tapped")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to handle notification tap: {e}")
            return False
    
    async def reschedule_all_notifications(self, user_id: str) -> bool:
        """
        Reschedule all notifications for a user
        """
        try:
            # Clear existing notifications
            await self.clear_user_notifications(user_id)
            
            # Reschedule daily updates
            await self.schedule_daily_update(user_id)
            
            # Reschedule reminder notifications
            if self.firebase_service:
                from ..reminder_system.reminder_service import ReminderService
                reminder_service = ReminderService(self.firebase_service)
                reminders = await reminder_service.load_reminders(user_id)
                
                for reminder in reminders:
                    await self.schedule_reminder_notification(user_id, reminder)
            
            logger.info(f"All notifications rescheduled for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to reschedule notifications: {e}")
            return False
    
    def get_notification_statistics(self, user_id: str) -> Dict[str, Any]:
        """
        Get notification statistics
        """
        try:
            user_notifications = [
                nid for nid in self.scheduled_notifications.keys() 
                if nid.startswith(f"user_{user_id}_")
            ]
            
            return {
                "total_scheduled": len(user_notifications),
                "reminder_notifications": len([n for n in user_notifications if n.startswith("reminder_")]),
                "engagement_notifications": len([n for n in user_notifications if n.startswith("engagement_")]),
                "daily_notifications": len([n for n in user_notifications if n.startswith("daily_")])
            }
            
        except Exception as e:
            logger.error(f"Failed to get notification statistics: {e}")
            return {}
