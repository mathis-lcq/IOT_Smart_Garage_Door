# Smart Garage IoT System

> A comprehensive IoT solution combining a Flutter mobile app with a Digital Twin backend platform for smart garage door control and monitoring.

[![Flutter](https://img.shields.io/badge/Flutter-3.10+-blue.svg)](https://flutter.dev/)
[![Python](https://img.shields.io/badge/Python-3.8+-green.svg)](https://www.python.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-4.4+-green.svg)](https://www.mongodb.com/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

---

## Overview

This project consists of two integrated systems:

1. **Smart Garage Mobile App (Flutter)** - A cross-platform mobile application for controlling and monitoring garage doors
2. **IoT Platform (Python/Flask)** - A Digital Twin framework providing persistent state management, REST APIs, and analytics

### Key Features

-  **Remote Garage Control** - Open/close garage door from anywhere via MQTT
-  **Digital Twin** - Virtual representation of physical garage with full state tracking
-  **PIN Management** - Multiple authorized users with unique PIN codes
-  **Geofencing** - Automatic garage operations based on location
-  **Activity Logging** - Complete history of all garage operations
-  **Push Notifications** - Real-time alerts for garage events
-  **Environmental Monitoring** - Temperature, humidity, motion sensors
-  **Dual Communication** - MQTT for real-time control, REST API for persistence
-  **Cross-Platform** - iOS and Android support

---

## Architecture

### System Structure

- **Flutter App**
  - `Client 1` (mobile user)
  - `Client 2` (mobile user)
  - Communicates with IoT Platform via REST API
- **IoT Platform (Flask + Digital Twin)**
  - Authentication + authorization
  - Garage command orchestration
  - Digital Twin state synchronization
  - REST API for mobile clients
- **Arduino (Garage Door Controller)**
  - Subscribes to command topics
  - Publishes status/log/pin sync events
- **MQTT Broker (HiveMQ)**
  - Real-time message bus between IoT Platform and Arduino
- **MongoDB**
  - Persists users, garages, logs, settings, and Digital Replica data

### Communication Flows

1. **Control flow**: Flutter Client → IoT Platform REST API → HiveMQ → Arduino
2. **Telemetry flow**: Arduino → HiveMQ → IoT Platform MQTT Handler → MongoDB
3. **Read flow**: Flutter Client ← IoT Platform REST API ← MongoDB

### Professional Diagram

See the dedicated diagram file for visualization tooling and architecture reviews:

![Architecture Image](./data/architecture.png)

---

## Quick Start

### Prerequisites

- **Backend**: Python 3.8+, MongoDB
- **Frontend**: Flutter SDK 3.10+
- **Hardware**: Arduino/ESP32 (optional for testing)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/smart-garage-iot.git
   cd smart-garage-iot/v2
   ```

2. **Start MongoDB**
   ```bash
   # macOS
   brew services start mongodb-community
   
   # Linux
   sudo systemctl start mongod
   ```

3. **Setup IoT Platform**
   ```bash
   cd iot_platform
   pip install -r requirements.txt
   python app.py
   ```

4. **Setup Flutter App**
   ```bash
   cd smart_garage_app
   flutter pub get
   flutter run
   ```

---

## Project Structure

```
v2/
├── iot_platform/              # Backend (Python/Flask)
│   ├── app.py                 # Main server
│   ├── config/                # Configuration files
│   ├── src/
│   │   ├── application/       # REST API endpoints
│   │   ├── digital_twin/      # Digital Twin core
│   │   ├── services/          # Business logic
│   │   └── virtualization/    # Digital Replica factory
│   ├── test_garage_api.py     # API test suite
│   └── demo.sh                # Interactive demo
│
├── smart_garage_app/          # Frontend (Flutter)
│   ├── lib/
│   │   ├── config/            # App configuration
│   │   ├── models/            # Data models
│   │   ├── providers/         # State management
│   │   ├── screens/           # UI screens
│   │   ├── services/          # API clients
│   │   └── widgets/           # Reusable widgets
│   └── pubspec.yaml
│
├── arduino.ino                # Arduino/ESP32 firmware
```

---

## API Endpoints

### REST API (Complete Endpoint Table)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/health` | No | Health check |
| POST | `/api/dt/` | No | Create digital twin |
| GET | `/api/dt/` | No | List digital twins |
| GET | `/api/dt/<dt_id>` | No | Get digital twin details |
| POST | `/api/dt/<dt_id>/services` | No | Add service to digital twin |
| GET | `/api/dr/<dr_type>/<dr_id>` | No | Get digital replica details |
| POST | `/api/dt-management/assign/<dt_id>` | No | Assign DR to DT |
| GET | `/api/dt-management/stats/<dt_id>` | No | Get DT statistics |
| POST | `/api/garage/auth/register` | No | Register user |
| POST | `/api/garage/auth/login` | No | Login with username + PIN |
| POST | `/api/garage/auth/login-pin` | No | Login with PIN only |
| POST | `/api/garage/auth/refresh` | Bearer token | Refresh JWT token |
| POST | `/api/garage/auth/grant-garage` | Bearer token | Grant user access to a garage |
| POST | `/api/garage/create` | Bearer token | Create smart garage DR + DT |
| GET | `/api/garage/<garage_id>` | Bearer token + garage access | Get garage details |
| GET | `/api/garage/<garage_id>/status` | Bearer token + garage access | Get door status + last update |
| POST | `/api/garage/<garage_id>/command` | Bearer token + garage access | Send garage command |
| GET | `/api/garage/<garage_id>/pins` | Bearer token + garage access | List authorized PIN entries |
| POST | `/api/garage/<garage_id>/pins` | Bearer token + garage access | Add authorized PIN |
| DELETE | `/api/garage/<garage_id>/pins/<pin_hash>` | Bearer token + garage access | Remove authorized PIN |
| GET | `/api/garage/<garage_id>/activity-logs` | Bearer token + garage access | Get activity logs |
| GET | `/api/garage/<garage_id>/users` | Bearer token + garage access | Get garage users |
| DELETE | `/api/garage/<garage_id>/users/<user_id>` | Bearer token + garage access | Remove user from garage |
| GET | `/api/garage/owner/<owner_id>` | Bearer token | List garages by owner |
| PUT | `/api/garage/<garage_id>/device` | Bearer token + garage access | Link Arduino device ID |
| PUT | `/api/garage/<garage_id>/geofence` | Bearer token + garage access | Enable/disable geofence |


---

## Testing

### Backend Tests
```bash
cd iot_platform

# Run automated test suite
python test_garage_api.py

# Run interactive demo
./demo.sh
```

### Frontend Tests
```bash
cd smart_garage_app

# Analyze code
flutter analyze

# Run tests
flutter test

# Run app
flutter run
```

---

## Technology Stack

### Backend
- **Framework**: Flask 3.1.0
- **Database**: MongoDB 4.4+
- **MQTT**: mosquitto/hivemq
- **Language**: Python 3.8+
- **Key Libraries**: pymongo, Flask-CORS, PyYAML

### Frontend
- **Framework**: Flutter 3.10+
- **Language**: Dart
- **State Management**: Provider
- **Key Packages**: 
  - `mqtt_client` - MQTT communication
  - `http` - REST API client
  - `geolocator` - Location services
  - `flutter_local_notifications` - Push notifications

### Hardware
- **MCU**: Arduino/ESP32
- **Communication**: MQTT over WiFi
- **Sensors**: Door position

---

## Configuration

### Backend Configuration
```yaml
# iot_platform/config/database.yaml
database:
  connection:
    host: "localhost"
    port: 27017
  settings:
    name: "digital_twin_db"
```

### Frontend Configuration
```dart
// smart_garage_app/lib/config/app_config.dart
static const String iotPlatformUrl = 'http://localhost:5000/api';
static const String mqttBroker = 'broker.hivemq.com';
```
