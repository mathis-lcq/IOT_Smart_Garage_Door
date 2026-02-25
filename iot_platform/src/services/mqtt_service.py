"""
MQTT Service for IoT Platform
Handles MQTT publishing to broker (commands, notifications, etc.)
"""
import paho.mqtt.client as mqtt
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class MQTTService:
    """Service for publishing MQTT messages to the broker"""

    def __init__(self, broker: str = "broker.hivemq.com", port: int = 1883):
        self.broker = broker
        self.port = port
        self.client = None
        self.connected = False
        self._setup_client()

    def _setup_client(self):
        """Setup MQTT client"""
        try:
            client_id = f"iot_platform_{datetime.now().timestamp()}"
            self.client = mqtt.Client(
                client_id=client_id,
                callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
            )
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.reconnect_delay_set(min_delay=1, max_delay=10)
            
            # Connect to broker
            self.client.connect(self.broker, self.port, 60)
            self.client.loop_start()
            
            logger.info(f"MQTT Service initialized: {self.broker}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to setup MQTT client: {e}")
            self.connected = False

    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to broker"""
        if rc == 0:
            self.connected = True
            logger.info("MQTT Service connected to broker")
        else:
            self.connected = False
            logger.error(f"MQTT connection failed with code: {rc}")

    def _on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from broker"""
        self.connected = False
        if rc != 0:
            logger.warning(f"Unexpected MQTT disconnection: {rc}")
            # Auto-reconnect is handled by paho-mqtt library

    def _ensure_connected(self, timeout_seconds: float = 3.0) -> bool:
        """Ensure MQTT is connected, retrying briefly if needed"""
        if self.connected:
            return True

        if not self.client:
            self._setup_client()

        if not self.client:
            return False

        try:
            self.client.reconnect()
        except Exception as e:
            logger.warning(f"MQTT reconnect attempt failed: {e}")

        # Wait briefly for on_connect callback
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            if self.connected:
                return True
            time.sleep(0.1)

        return self.connected

    def publish_command(
        self,
        garage_id: str,
        command: str,
        user_id: Optional[str] = None,
        **kwargs
    ) -> bool:
        """
        Publish a command to garage via MQTT
        
        Args:
            garage_id: ID of the garage
            command: Command to send (open_door, close_door, stop_door)
            user_id: ID of the user sending the command
            **kwargs: Additional command parameters
            
        Returns:
            bool: True if published successfully
        """
        if not self._ensure_connected():
            logger.error("Cannot publish command: MQTT not connected")
            return False

        try:
            topic = "smart_garage/command"
            payload = {
                "garage_id": garage_id,
                "command": command,
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat() + 'Z',
                **kwargs
            }
            
            message = json.dumps(payload)
            result = self.client.publish(topic, message, qos=1, retain=False)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"Published command to MQTT: {command} for garage {garage_id}")
                return True
            else:
                logger.error(f"Failed to publish command: {result.rc}")
                return False
                
        except Exception as e:
            logger.error(f"Error publishing command to MQTT: {e}")
            return False

    def publish_status(self, garage_id: str, status_data: Dict[str, Any]) -> bool:
        """
        Publish status update to MQTT
        
        Args:
            garage_id: ID of the garage
            status_data: Status data to publish
            
        Returns:
            bool: True if published successfully
        """
        if not self._ensure_connected():
            logger.error("Cannot publish status: MQTT not connected")
            return False

        try:
            topic = "smart_garage/status"
            payload = {
                "garage_id": garage_id,
                "timestamp": datetime.utcnow().isoformat() + 'Z',
                **status_data
            }
            
            message = json.dumps(payload)
            result = self.client.publish(topic, message, qos=1, retain=True)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"Published status to MQTT for garage {garage_id}")
                return True
            else:
                logger.error(f"Failed to publish status: {result.rc}")
                return False
                
        except Exception as e:
            logger.error(f"Error publishing status to MQTT: {e}")
            return False

    def publish_notification(
        self, garage_id: str, notification_type: str, message: str, **kwargs
    ) -> bool:
        """
        Publish notification to MQTT
        
        Args:
            garage_id: ID of the garage
            notification_type: Type of notification (alert, warning, info)
            message: Notification message
            **kwargs: Additional notification data
            
        Returns:
            bool: True if published successfully
        """
        if not self._ensure_connected():
            logger.error("Cannot publish notification: MQTT not connected")
            return False

        try:
            topic = f"smart_garage/notifications"
            payload = {
                "garage_id": garage_id,
                "type": notification_type,
                "message": message,
                "timestamp": datetime.utcnow().isoformat() + 'Z',
                **kwargs
            }
            
            message_str = json.dumps(payload)
            result = self.client.publish(topic, message_str, qos=1, retain=False)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"Published notification to MQTT for garage {garage_id}")
                return True
            else:
                logger.error(f"Failed to publish notification: {result.rc}")
                return False
                
        except Exception as e:
            logger.error(f"Error publishing notification to MQTT: {e}")
            return False

    def disconnect(self):
        """Disconnect from MQTT broker"""
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self.connected = False
            logger.info("MQTT Service disconnected")

    @property
    def is_connected(self) -> bool:
        """Check if MQTT is connected"""
        return self.connected
