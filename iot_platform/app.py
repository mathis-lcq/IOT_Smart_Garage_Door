from flask import Flask
from flask_cors import CORS
import logging
from src.virtualization.digital_replica.schema_registry import SchemaRegistry
from src.services.database_service import DatabaseService
from src.digital_twin.dt_factory import DTFactory
from src.application.api import register_api_blueprints
from config.config_loader import ConfigLoader
from src.services.mqtt_service import MQTTService
from src.services.auth_service import AuthService
from src.services.notification_service import NotificationService
from src.application.mqtt_handler import GarageMQTTHandler


class FlaskServer:
    def __init__(self):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        self.app = Flask(__name__)
        CORS(self.app)
        self._init_components()
        self._register_blueprints()

    def _init_components(self):
        """Initialize all required components and store them in app config"""
        schema_registry = SchemaRegistry()
        
        # Load smart_garage schema
        schema_registry.load_schema('smart_garages', 'src/virtualization/templates/smart_garage_schema.yaml')
        
        # Load database configuration
        db_config = ConfigLoader.load_database_config()
        connection_string = ConfigLoader.build_connection_string(db_config)

        # Initialize DatabaseService with populated schema_registry
        db_service = DatabaseService(
            connection_string=connection_string,
            db_name=db_config["settings"]["name"],
            schema_registry=schema_registry,
        )
        db_service.connect()

        # Initialize DTFactory
        dt_factory = DTFactory(db_service, schema_registry)
        
        # Initialize MQTT Service (for publishing commands to broker)
        mqtt_service = MQTTService(
            broker="broker.hivemq.com",
            port=1883,
        )
        
        # Initialize Authentication Service
        auth_service = AuthService(db_service)
        
        # Initialize Notification Service
        notification_service = NotificationService(db_service, mqtt_service)
        
        # Initialize MQTT Handler (for receiving messages from Arduino)
        mqtt_config = {
            "broker": "broker.hivemq.com",
            "port": 1883,
            "status_topic": "smart_garage/status",
            "logs_topic": "smart_garage/logs",
            "pins_topic": "smart_garage/pins",
        }
        self.app.config["MQTT_CONFIG"] = mqtt_config
        self.mqtt_handler = GarageMQTTHandler(self.app)
        self.mqtt_handler.start()

        # Store references
        self.app.config["SCHEMA_REGISTRY"] = schema_registry
        self.app.config["DB_SERVICE"] = db_service
        self.app.config["DT_FACTORY"] = dt_factory
        self.app.config["MQTT_SERVICE"] = mqtt_service
        self.app.config["AUTH_SERVICE"] = auth_service
        self.app.config["NOTIFICATION_SERVICE"] = notification_service
        self.app.config["MQTT_CONFIG"] = mqtt_config

    def _register_blueprints(self):
        """Register all API blueprints"""
        register_api_blueprints(self.app)

    def run(self, host="0.0.0.0", port=5001, debug=True):
        """Run the Flask server"""
        try:
            self.app.run(host=host, port=port, debug=debug)
        finally:
            # Cleanup on server shutdown
            if "DB_SERVICE" in self.app.config:
                self.app.config["DB_SERVICE"].disconnect()
            if "MQTT_SERVICE" in self.app.config:
                self.app.config["MQTT_SERVICE"].disconnect()
            if hasattr(self, 'mqtt_handler'):
                self.mqtt_handler.stop()


if __name__ == "__main__":
    server = FlaskServer()
    server.run()
