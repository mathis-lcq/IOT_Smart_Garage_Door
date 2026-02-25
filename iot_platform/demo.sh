#!/bin/bash

# Demo script for Smart Garage IoT Platform Integration
# This script demonstrates a complete workflow from garage creation to operation

echo "╔════════════════════════════════════════════════════════════╗"
echo "║  Smart Garage IoT Platform - Integration Demo             ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Configuration
BASE_URL="http://localhost:5001/api"
OWNER_ID="demo_user_001"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print section headers
print_section() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${BLUE}$1${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

# Function to print success
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

# Function to print error
print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Function to print info
print_info() {
    echo -e "${YELLOW}ℹ $1${NC}"
}

# Check if server is running
print_section "1. Checking Server Status"
if curl -s "$BASE_URL/../" > /dev/null 2>&1; then
    print_success "IoT Platform server is running"
else
    print_error "Server is not running. Please start it with: python app.py"
    exit 1
fi

# Create a new garage
print_section "2. Creating New Smart Garage"
CREATE_RESPONSE=$(curl -s -X POST "$BASE_URL/garage/create" \
    -H "Content-Type: application/json" \
    -d '{
        "name": "Demo Garage",
        "location": "123 Demo Street, Smart City",
        "owner_id": "'$OWNER_ID'",
        "garage_type": "residential",
        "description": "Demo garage for testing"
    }')

GARAGE_ID=$(echo $CREATE_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['dr_id'])" 2>/dev/null)
DT_ID=$(echo $CREATE_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['dt_id'])" 2>/dev/null)

if [ -n "$GARAGE_ID" ]; then
    print_success "Garage created successfully"
    print_info "Garage ID: $GARAGE_ID"
    print_info "Digital Twin ID: $DT_ID"
else
    print_error "Failed to create garage"
    exit 1
fi

sleep 1

# Get garage details
print_section "3. Retrieving Garage Details"
GARAGE_DETAILS=$(curl -s "$BASE_URL/garage/$GARAGE_ID")
echo "$GARAGE_DETAILS" | python3 -m json.tool
print_success "Garage details retrieved"

sleep 1

# Get initial status
print_section "4. Checking Initial Status"
STATUS=$(curl -s "$BASE_URL/garage/$GARAGE_ID/status")
echo "$STATUS" | python3 -m json.tool
print_success "Status retrieved"

sleep 1

# Simulate opening the door
print_section "5. Opening Garage Door"
OPEN_RESPONSE=$(curl -s -X POST "$BASE_URL/garage/$GARAGE_ID/command" \
    -H "Content-Type: application/json" \
    -d '{
        "command": "open_door",
        "user_id": "'$OWNER_ID'"
    }')
echo "$OPEN_RESPONSE" | python3 -m json.tool
print_success "Open command sent"

sleep 2

# Simulate sensor update (door fully open)
print_section "6. Updating Sensor Data (Door Open)"
SENSOR_RESPONSE=$(curl -s -X PUT "$BASE_URL/garage/$GARAGE_ID/sensor-data" \
    -H "Content-Type: application/json" \
    -d '{
        "door_position": 100,
        "temperature": 23.5,
        "humidity": 58.0,
        "motion_detected": true
    }')
echo "$SENSOR_RESPONSE" | python3 -m json.tool
print_success "Sensor data updated (door fully open)"

sleep 2

# Check status after opening
print_section "7. Checking Status After Opening"
STATUS=$(curl -s "$BASE_URL/garage/$GARAGE_ID/status")
echo "$STATUS" | python3 -m json.tool
print_success "Status retrieved"

sleep 2

# Simulate closing the door
print_section "8. Closing Garage Door"
CLOSE_RESPONSE=$(curl -s -X POST "$BASE_URL/garage/$GARAGE_ID/command" \
    -H "Content-Type: application/json" \
    -d '{
        "command": "close_door",
        "user_id": "'$OWNER_ID'"
    }')
echo "$CLOSE_RESPONSE" | python3 -m json.tool
print_success "Close command sent"

sleep 2

# Update sensors (door closed)
print_section "9. Updating Sensor Data (Door Closed)"
SENSOR_RESPONSE=$(curl -s -X PUT "$BASE_URL/garage/$GARAGE_ID/sensor-data" \
    -H "Content-Type: application/json" \
    -d '{
        "door_position": 0,
        "temperature": 22.8,
        "humidity": 60.0,
        "motion_detected": false
    }')
echo "$SENSOR_RESPONSE" | python3 -m json.tool
print_success "Sensor data updated (door closed)"

sleep 1

# Add an authorized PIN
print_section "10. Adding Authorized PIN"
PIN_RESPONSE=$(curl -s -X POST "$BASE_URL/garage/$GARAGE_ID/pins" \
    -H "Content-Type: application/json" \
    -d '{
        "pin": "123456",
        "user_name": "John Doe",
        "admin_id": "'$OWNER_ID'"
    }')
echo "$PIN_RESPONSE" | python3 -m json.tool
print_success "PIN added for John Doe"

sleep 1

# Toggle light
print_section "11. Toggling Garage Light"
LIGHT_RESPONSE=$(curl -s -X POST "$BASE_URL/garage/$GARAGE_ID/command" \
    -H "Content-Type: application/json" \
    -d '{
        "command": "toggle_light",
        "state": "on",
        "user_id": "'$OWNER_ID'"
    }')
echo "$LIGHT_RESPONSE" | python3 -m json.tool
print_success "Light turned on"

sleep 1

# Get activity logs
print_section "12. Retrieving Activity Logs"
LOGS=$(curl -s "$BASE_URL/garage/$GARAGE_ID/activity-logs?limit=10")
echo "$LOGS" | python3 -m json.tool
print_success "Activity logs retrieved"

sleep 1

# Get all garages for owner
print_section "13. Listing All Garages for Owner"
GARAGES=$(curl -s "$BASE_URL/garage/owner/$OWNER_ID")
GARAGE_COUNT=$(echo "$GARAGES" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['garages']))" 2>/dev/null)
print_success "Found $GARAGE_COUNT garage(s) for owner"

sleep 1

# Final summary
print_section "Demo Complete - Summary"
echo ""
echo "┌─────────────────────────────────────────────────────────┐"
echo "│  Created and operated a Smart Garage via IoT Platform  │"
echo "└─────────────────────────────────────────────────────────┘"
echo ""
echo "Garage ID:        $GARAGE_ID"
echo "Digital Twin ID:  $DT_ID"
echo "Owner ID:         $OWNER_ID"
echo ""
echo "Operations performed:"
echo "  ✓ Created garage and Digital Twin"
echo "  ✓ Retrieved garage details"
echo "  ✓ Opened garage door"
echo "  ✓ Updated sensor data (open)"
echo "  ✓ Closed garage door"
echo "  ✓ Updated sensor data (closed)"
echo "  ✓ Added authorized PIN"
echo "  ✓ Toggled garage light"
echo "  ✓ Retrieved activity logs"
echo "  ✓ Listed garages by owner"
echo ""
print_success "Demo completed successfully!"
echo ""
echo "You can view the data in MongoDB:"
echo "  $ mongosh"
echo "  > use digital_twin_db"
echo "  > db.smart_garages.findOne({_id: '$GARAGE_ID'})"
echo "  > db.digital_twins.findOne({_id: '$DT_ID'})"
echo ""
echo "To clean up:"
echo "  > db.smart_garages.deleteOne({_id: '$GARAGE_ID'})"
echo "  > db.digital_twins.deleteOne({_id: '$DT_ID'})"
echo ""
