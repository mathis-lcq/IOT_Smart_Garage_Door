#!/usr/bin/env python3
"""
Test script for Smart Garage IoT Platform integration
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:5001/api"

def print_section(title):
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_create_garage():
    print_section("TEST 1: Create Smart Garage")
    
    data = {
        "name": "Test Garage",
        "location": "123 Test Street",
        "owner_id": "test_user_001",
        "garage_type": "residential",
        "description": "Test garage for integration testing"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/garage/create", json=data)
        print(f"Status: {response.status_code}")
        result = response.json()
        print(json.dumps(result, indent=2))
        
        if response.status_code == 201:
            return result['dr_id'], result['dt_id']
        else:
            print("❌ Failed to create garage")
            return None, None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None, None

def test_get_garage(garage_id):
    print_section("TEST 2: Get Garage Details")
    
    try:
        response = requests.get(f"{BASE_URL}/garage/{garage_id}")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(json.dumps(result, indent=2))
            print("✅ Garage retrieved successfully")
            return True
        else:
            print(f"❌ Failed: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_get_status(garage_id):
    print_section("TEST 3: Get Garage Status")
    
    try:
        response = requests.get(f"{BASE_URL}/garage/{garage_id}/status")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(json.dumps(result, indent=2))
            print("✅ Status retrieved successfully")
            return True
        else:
            print(f"❌ Failed: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_send_command(garage_id, command):
    print_section(f"TEST 4: Send Command - {command}")
    
    data = {
        "command": command,
        "user_id": "test_user_001"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/garage/{garage_id}/command", json=data)
        print(f"Status: {response.status_code}")
        result = response.json()
        print(json.dumps(result, indent=2))
        
        if response.status_code == 200:
            print(f"✅ Command '{command}' sent successfully")
            return True
        else:
            print(f"❌ Failed to send command")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_update_sensor_data(garage_id):
    print_section("TEST 5: Update Sensor Data")
    
    data = {
        "temperature": 22.5,
        "humidity": 65.0,
        "motion_detected": True,
        "door_position": 50
    }
    
    try:
        response = requests.put(f"{BASE_URL}/garage/{garage_id}/sensor-data", json=data)
        print(f"Status: {response.status_code}")
        result = response.json()
        print(json.dumps(result, indent=2))
        
        if response.status_code == 200:
            print("✅ Sensor data updated successfully")
            return True
        else:
            print(f"❌ Failed to update sensor data")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_add_pin(garage_id):
    print_section("TEST 6: Add Authorized PIN")
    
    data = {
        "pin": "123456",
        "user_name": "John Doe",
        "admin_id": "test_user_001"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/garage/{garage_id}/pins", json=data)
        print(f"Status: {response.status_code}")
        result = response.json()
        print(json.dumps(result, indent=2))
        
        if response.status_code in [200, 201]:
            print("✅ PIN added successfully")
            return True
        else:
            print(f"❌ Failed to add PIN")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_get_activity_logs(garage_id):
    print_section("TEST 7: Get Activity Logs")
    
    try:
        response = requests.get(f"{BASE_URL}/garage/{garage_id}/activity-logs?limit=10")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"Number of logs: {len(result['activity_logs'])}")
            print(json.dumps(result, indent=2))
            print("✅ Activity logs retrieved successfully")
            return True
        else:
            print(f"❌ Failed: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_get_garages_by_owner(owner_id):
    print_section("TEST 8: Get Garages by Owner")
    
    try:
        response = requests.get(f"{BASE_URL}/garage/owner/{owner_id}")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"Number of garages: {len(result['garages'])}")
            print(json.dumps(result, indent=2))
            print("✅ Garages retrieved successfully")
            return True
        else:
            print(f"❌ Failed: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    print("\n" + "#"*60)
    print("#  Smart Garage IoT Platform Integration Test Suite")
    print("#"*60)
    print(f"\nTesting Server: {BASE_URL}")
    print(f"Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL.replace('/api', '')}/")
        print("✅ Server is running\n")
    except Exception as e:
        print(f"❌ Server is not running: {e}")
        print("\nPlease start the server with: python app.py")
        return
    
    # Run tests
    results = []
    
    # Test 1: Create garage
    garage_id, dt_id = test_create_garage()
    results.append(("Create Garage", garage_id is not None))
    
    if not garage_id:
        print("\n❌ Cannot continue tests without a garage ID")
        return
    
    time.sleep(1)
    
    # Test 2: Get garage
    results.append(("Get Garage", test_get_garage(garage_id)))
    time.sleep(0.5)
    
    # Test 3: Get status
    results.append(("Get Status", test_get_status(garage_id)))
    time.sleep(0.5)
    
    # Test 4: Send commands
    results.append(("Open Door Command", test_send_command(garage_id, "open_door")))
    time.sleep(0.5)
    results.append(("Close Door Command", test_send_command(garage_id, "close_door")))
    time.sleep(0.5)
    
    # Test 5: Update sensors
    results.append(("Update Sensor Data", test_update_sensor_data(garage_id)))
    time.sleep(0.5)
    
    # Test 6: Add PIN
    results.append(("Add PIN", test_add_pin(garage_id)))
    time.sleep(0.5)
    
    # Test 7: Get logs
    results.append(("Get Activity Logs", test_get_activity_logs(garage_id)))
    time.sleep(0.5)
    
    # Test 8: Get by owner
    results.append(("Get Garages by Owner", test_get_garages_by_owner("test_user_001")))
    
    # Summary
    print_section("TEST SUMMARY")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    print(f"Success Rate: {(passed/total)*100:.1f}%")
    
    print(f"\nTest Garage ID: {garage_id}")
    print(f"Digital Twin ID: {dt_id}")
    
    print("\n" + "#"*60)
    print("#  Test Complete!")
    print("#"*60 + "\n")

if __name__ == "__main__":
    main()
