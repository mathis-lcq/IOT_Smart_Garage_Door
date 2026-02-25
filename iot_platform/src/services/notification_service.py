"""
Notification Service for IoT Platform
Handles push notifications, emails, webhooks, etc.
"""
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum

logger = logging.getLogger(__name__)


class NotificationType(Enum):
    """Types of notifications"""
    ALERT = "alert"  # Critical alerts (security breach, malfunction)
    WARNING = "warning"  # Warnings (door opened too long, unusual activity)
    INFO = "info"  # Information (door closed, system ready)
    STATUS = "status"  # Status updates (temperature, humidity)


class NotificationService:
    """Service for sending notifications"""

    def __init__(self, db_service, mqtt_service):
        self.db_service = db_service
        self.mqtt_service = mqtt_service
        self._init_notifications_collection()

    def _init_notifications_collection(self):
        """Initialize notifications collection in MongoDB"""
        try:
            db = self.db_service.db
            if "notifications" not in db.list_collection_names():
                db.create_collection("notifications")
                notifications_collection = db["notifications"]
                notifications_collection.create_index("garage_id")
                notifications_collection.create_index("user_id")
                notifications_collection.create_index("created_at")
                logger.info("Notifications collection created")
        except Exception as e:
            logger.error(f"Failed to initialize notifications collection: {e}")

    def send_notification(
        self,
        garage_id: str,
        notification_type: NotificationType,
        title: str,
        message: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Send a notification
        
        Args:
            garage_id: ID of the garage
            notification_type: Type of notification
            title: Notification title
            message: Notification message
            user_id: User ID (if notification is for specific user)
            metadata: Additional metadata
            
        Returns:
            bool: True if sent successfully
        """
        try:
            notification_data = {
                "garage_id": garage_id,
                "user_id": user_id,
                "type": notification_type.value,
                "title": title,
                "message": message,
                "metadata": metadata or {},
                "created_at": datetime.utcnow(),
                "read": False,
            }

            # Store in database
            notifications_collection = self.db_service.db["notifications"]
            result = notifications_collection.insert_one(notification_data)
            
            if not result.inserted_id:
                logger.error("Failed to store notification in database")
                return False

            # Publish to MQTT for real-time delivery
            mqtt_success = self.mqtt_service.publish_notification(
                garage_id=garage_id,
                notification_type=notification_type.value,
                message=f"{title}: {message}",
                user_id=user_id,
                metadata=metadata,
            )

            if mqtt_success:
                logger.info(
                    f"Notification sent: {notification_type.value} for garage {garage_id}"
                )
                return True
            else:
                logger.warning("Notification stored but MQTT publish failed")
                return False

        except Exception as e:
            logger.error(f"Error sending notification: {e}")
            return False

    def send_alert(
        self, garage_id: str, title: str, message: str, **kwargs
    ) -> bool:
        """Send critical alert notification"""
        return self.send_notification(
            garage_id=garage_id,
            notification_type=NotificationType.ALERT,
            title=title,
            message=message,
            **kwargs,
        )

    def send_warning(
        self, garage_id: str, title: str, message: str, **kwargs
    ) -> bool:
        """Send warning notification"""
        return self.send_notification(
            garage_id=garage_id,
            notification_type=NotificationType.WARNING,
            title=title,
            message=message,
            **kwargs,
        )

    def send_info(
        self, garage_id: str, title: str, message: str, **kwargs
    ) -> bool:
        """Send info notification"""
        return self.send_notification(
            garage_id=garage_id,
            notification_type=NotificationType.INFO,
            title=title,
            message=message,
            **kwargs,
        )

    def get_notifications(
        self,
        garage_id: str,
        user_id: Optional[str] = None,
        limit: int = 50,
        unread_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Get notifications for a garage
        
        Args:
            garage_id: Garage ID
            user_id: Filter by user ID
            limit: Maximum number of notifications
            unread_only: Return only unread notifications
            
        Returns:
            List: List of notifications
        """
        try:
            notifications_collection = self.db_service.db["notifications"]
            
            query = {"garage_id": garage_id}
            if user_id:
                query["user_id"] = user_id
            if unread_only:
                query["read"] = False

            notifications = list(
                notifications_collection.find(query)
                .sort("created_at", -1)
                .limit(limit)
            )

            # Convert ObjectId to string
            for notif in notifications:
                notif["_id"] = str(notif["_id"])

            return notifications

        except Exception as e:
            logger.error(f"Error getting notifications: {e}")
            return []

    def mark_as_read(self, notification_id: str) -> bool:
        """
        Mark notification as read
        
        Args:
            notification_id: Notification ID
            
        Returns:
            bool: True if marked successfully
        """
        try:
            from bson import ObjectId
            
            notifications_collection = self.db_service.db["notifications"]
            result = notifications_collection.update_one(
                {"_id": ObjectId(notification_id)},
                {"$set": {"read": True, "read_at": datetime.utcnow()}},
            )

            if result.modified_count > 0:
                logger.info(f"Notification {notification_id} marked as read")
                return True
            return False

        except Exception as e:
            logger.error(f"Error marking notification as read: {e}")
            return False

    def mark_all_as_read(self, garage_id: str, user_id: Optional[str] = None) -> int:
        """
        Mark all notifications as read
        
        Args:
            garage_id: Garage ID
            user_id: Filter by user ID
            
        Returns:
            int: Number of notifications marked as read
        """
        try:
            notifications_collection = self.db_service.db["notifications"]
            
            query = {"garage_id": garage_id, "read": False}
            if user_id:
                query["user_id"] = user_id

            result = notifications_collection.update_many(
                query, {"$set": {"read": True, "read_at": datetime.utcnow()}}
            )

            logger.info(
                f"Marked {result.modified_count} notifications as read for garage {garage_id}"
            )
            return result.modified_count

        except Exception as e:
            logger.error(f"Error marking all notifications as read: {e}")
            return 0

    def delete_old_notifications(self, days: int = 30) -> int:
        """
        Delete notifications older than specified days
        
        Args:
            days: Number of days to keep
            
        Returns:
            int: Number of notifications deleted
        """
        try:
            from datetime import timedelta
            
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            notifications_collection = self.db_service.db["notifications"]
            
            result = notifications_collection.delete_many(
                {"created_at": {"$lt": cutoff_date}}
            )

            logger.info(f"Deleted {result.deleted_count} old notifications")
            return result.deleted_count

        except Exception as e:
            logger.error(f"Error deleting old notifications: {e}")
            return 0
