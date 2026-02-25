from flask import current_app
import paho.mqtt.client as mqtt
from datetime import datetime
import json
import logging
import time
from threading import Thread, Event

logger = logging.getLogger(__name__)


class GarageMQTTHandler:
    def __init__(self, app):
        self.app = app
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        self._setup_mqtt()
        self.connected = False
        self.stopping = Event()
        self.reconnect_thread = None

    def _setup_mqtt(self):
        """Setup MQTT client with configuration from app"""
        config = self.app.config.get("MQTT_CONFIG", {})
        self.broker = config.get("broker", "broker.hivemq.com")
        self.port = config.get("port", 1883)
        self.status_topic = config.get("status_topic", "smart_garage/status")
        self.logs_topic = config.get("logs_topic", "smart_garage/logs")
        self.pins_topic = config.get("pins_topic", "smart_garage/pins")

    def start(self):
        """Start MQTT client in non-blocking way"""
        try:
            self.client.loop_start()
            self._connect()
            self.reconnect_thread = Thread(target=self._reconnection_loop)
            self.reconnect_thread.daemon = True
            self.reconnect_thread.start()
            logger.info("MQTT handler started")
        except Exception as e:
            logger.error(f"Error starting MQTT handler: {e}")

    def stop(self):
        """Stop MQTT client"""
        self.stopping.set()
        if self.reconnect_thread:
            self.reconnect_thread.join(timeout=1.0)
        self.client.loop_stop()
        if self.connected:
            self.client.disconnect()
        logger.info("MQTT handler stopped")

    def _connect(self):
        """Attempt to connect to the broker"""
        try:
            self.client.connect(self.broker, self.port, 60)
            logger.info(f"Attempting connection to {self.broker}:{self.port}")
        except Exception as e:
            logger.error(f"Connection attempt failed: {e}")
            self.connected = False

    def _reconnection_loop(self):
        """Background thread that handles reconnection"""
        while not self.stopping.is_set():
            if not self.connected:
                logger.info("Attempting to reconnect...")
                try:
                    self._connect()
                except Exception as e:
                    logger.error(f"Reconnection attempt failed: {e}")
            time.sleep(5)

    def _on_connect(self, client, userdata, flags, rc):
        """Handle connection to broker"""
        if rc == 0:
            self.connected = True
            logger.info("Connected to MQTT broker")
            client.subscribe(self.status_topic)
            client.subscribe(self.logs_topic)
            client.subscribe(self.pins_topic)
            logger.info(
                f"Subscribed to {self.status_topic}, {self.logs_topic}, {self.pins_topic}"
            )
        else:
            self.connected = False
            logger.error(f"Failed to connect to MQTT broker with code: {rc}")

    def _on_disconnect(self, client, userdata, rc):
        """Handle disconnection from broker"""
        self.connected = False
        if rc != 0:
            logger.warning(f"Unexpected disconnection from MQTT broker: {rc}")

    @property
    def is_connected(self):
        """Check if client is currently connected"""
        return self.connected

    def _on_message(self, client, userdata, msg):
        """Handle incoming smart garage messages"""
        payload = msg.payload.decode(errors="ignore")
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON payload on {msg.topic}: {payload}")
            return

        with self.app.app_context():
            if msg.topic == self.status_topic:
                self._handle_status_message(data)
            elif msg.topic == self.logs_topic:
                self._handle_logs_message(data)
            elif msg.topic == self.pins_topic:
                self._handle_pins_message(data)

    def _handle_status_message(self, data):
        logger.info(f"Got MQTT status: {data}")
        
        garage_id = self._get_target_garage_id(data)
        if not garage_id:
            logger.warning("No garage found to update status")
            return

        update_data = {
            "metadata.updated_at": datetime.utcnow(),
        }
        if "status" in data:
            update_data["data.door_status"] = data["status"]
            logger.info(f"Updating door status to: {data['status']}")
        
        if "geofence_enabled" in data:
            update_data["data.geofence_enabled"] = bool(data["geofence_enabled"])
            logger.info(f"Updating geofence status to: {data['geofence_enabled']}")

        current_app.config["DB_SERVICE"].update_dr(
            "smart_garages", garage_id, update_data
        )
        logger.info(f"Garage status updated via MQTT: {garage_id}")

    def _handle_logs_message(self, data):
        garage_id = self._get_target_garage_id(data)
        if not garage_id:
            logger.warning("No garage found to update logs")
            return

        log_entry = {
            "timestamp": datetime.utcnow(),
            "event_type": data.get("type", "mqtt"),
            "details": data.get("message", ""),
            "user_id": data.get("source", "mqtt"),
        }

        garage = current_app.config["DB_SERVICE"].get_dr("smart_garages", garage_id)
        if not garage:
            logger.warning(f"Garage not found: {garage_id}")
            return
        logs = garage.get("data", {}).get("activity_logs", [])
        logs.append(log_entry)

        current_app.config["DB_SERVICE"].update_dr(
            "smart_garages",
            garage_id,
            {
                "data.activity_logs": logs,
                "metadata.updated_at": datetime.utcnow(),
            },
        )
        logger.info(f"Garage activity log updated via MQTT: {garage_id}")

    def _handle_pins_message(self, data):
        garage_id = self._get_target_garage_id(data)
        if not garage_id:
            logger.warning("No garage found to update pins")
            return

        pins = data.get("authorized_pins") or data.get("pins")
        if pins is None:
            logger.warning("No pins in MQTT payload")
            return

        current_app.config["DB_SERVICE"].update_dr(
            "smart_garages",
            garage_id,
            {
                "data.authorized_pins": pins,
                "metadata.updated_at": datetime.utcnow(),
            },
        )
        logger.info(f"Garage pins updated via MQTT: {garage_id}")

    def _get_target_garage_id(self, data):
        """Get garage ID from data, trying multiple strategies:
        1. Explicit garage_id in message
        2. device_id lookup (Arduino MAC address)
        3. Fallback to first garage in database
        """
        # Strategy 1: Explicit garage_id
        garage_id = data.get("garage_id")
        if garage_id:
            return garage_id
        
        # Strategy 2: Look up by device_id (most common for production)
        device_id = data.get("device_id")
        if device_id:
            garages = current_app.config["DB_SERVICE"].query_drs("smart_garages")
            for garage in garages:
                if garage.get("metadata", {}).get("device_id") == device_id:
                    logger.info(f"Found garage by device_id {device_id}: {garage.get('_id')}")
                    return garage.get("_id")
            logger.warning(f"No garage found for device_id: {device_id}")
        
        # Strategy 3: Fallback to first garage (backward compatibility)
        garages = current_app.config["DB_SERVICE"].query_drs("smart_garages")
        if garages:
            logger.warning(f"Falling back to first garage: {garages[0].get('_id')}")
            return garages[0].get("_id")
        
        return None
