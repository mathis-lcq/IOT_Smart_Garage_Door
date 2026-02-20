import 'dart:async';
import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import '../config/app_config.dart';
import 'notification_service.dart';

class GeofenceService {
  static final GeofenceService _instance = GeofenceService._internal();
  factory GeofenceService() => _instance;
  GeofenceService._internal();

  final FlutterLocalNotificationsPlugin _notifications =
      FlutterLocalNotificationsPlugin();

  Timer? _locationTimer;
  bool _isInsideGeofence = false;
  bool _isServiceRunning = false;
  
  // Override coordinates for testing
  double? _testLatitude;
  double? _testLongitude;
  
  // Callback to get garage status
  bool Function()? _getGarageStatus;
  
  // Callback to get current username
  String Function()? _getUsername;

  // Callbacks to execute commands
  Future<bool> Function(String username)? _openGarage;
  Future<bool> Function(String username)? _closeGarage;

  // Initialize geofencing service
  Future<void> init() async {
    const androidSettings = AndroidInitializationSettings('@mipmap/ic_launcher');
    const iosSettings = DarwinInitializationSettings(
      requestAlertPermission: true,
      requestBadgePermission: true,
      requestSoundPermission: true,
    );
    const initSettings = InitializationSettings(
      android: androidSettings,
      iOS: iosSettings,
    );
    await _notifications.initialize(initSettings);
  }

  // Check and request location permissions
  Future<bool> checkPermissions() async {
    bool serviceEnabled;
    LocationPermission permission;

    serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      return false;
    }

    permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied) {
        return false;
      }
    }

    if (permission == LocationPermission.deniedForever) {
      return false;
    }

    // Request background location permission
    if (permission == LocationPermission.whileInUse) {
      permission = await Geolocator.requestPermission();
    }

    return true;
  }

  // Set callback to get garage status
  void setGarageStatusCallback(bool Function() callback) {
    _getGarageStatus = callback;
  }
  
  // Set callback to get current username
  void setUsernameCallback(String Function() callback) {
    _getUsername = callback;
  }

  // Set callbacks to execute garage commands
  void setGarageCommandCallbacks({
    required Future<bool> Function(String username) open,
    required Future<bool> Function(String username) close,
  }) {
    _openGarage = open;
    _closeGarage = close;
  }
  
  // Set test coordinates
  void setTestCoordinates(double lat, double lng) {
    _testLatitude = lat;
    _testLongitude = lng;
    print('Test coordinates set');
  }
  
  // Clear test coordinates
  void clearTestCoordinates() {
    _testLatitude = null;
    _testLongitude = null;
    print('Test coordinates cleared');
  }
  
  // Start geofencing monitoring
  Future<void> startMonitoring() async {
    if (_isServiceRunning) {
      return;
    }

    final hasPermission = await checkPermissions();
    if (!hasPermission) {
      print('❌ Location permissions denied');
      return;
    }

    _isServiceRunning = true;
    print('✅ ========== GEOFENCING STARTED ==========');
    final targetLat = _testLatitude ?? AppConfig.garageLatitude;
    final targetLng = _testLongitude ?? AppConfig.garageLongitude;
    print('🏠 Garage: $targetLat, $targetLng ${_testLatitude != null ? "(TEST)" : ""}');

    // Check location every 5 seconds
    _locationTimer = Timer.periodic(const Duration(seconds: 5), (timer) async {
      await _checkGeofence();
    });

    // Initial check
    await _checkGeofence();
  }

  // Stop geofencing monitoring
  void stopMonitoring() {
    _locationTimer?.cancel();
    _locationTimer = null;
    _isServiceRunning = false;
    print('End geofencing ');
  }

  // Check if user is inside geofence
  Future<void> _checkGeofence() async {
    try {
      final position = await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
      );

      final targetLat = _testLatitude ?? AppConfig.garageLatitude;
      final targetLng = _testLongitude ?? AppConfig.garageLongitude;
      
      final distance = Geolocator.distanceBetween(
        position.latitude,
        position.longitude,
        targetLat,
        targetLng,
      );

      print('...position: ${position.latitude.toStringAsFixed(2)}, ${position.longitude.toStringAsFixed(2)} - distance: ${distance.toStringAsFixed(1)}m (r: ${AppConfig.geofenceRadius}m)');

      final isInside = distance <= AppConfig.geofenceRadius;

      // Trigger events on state change
      if (isInside != _isInsideGeofence) {
        _isInsideGeofence = isInside;

        if (isInside) {
          print('============== ENTRY ZONE ==============');
          await _onEnterGeofence(position.latitude, position.longitude, distance);
        } else {
          print('============== EXIT ZONE ==============');
          await _onExitGeofence(position.latitude, position.longitude, distance);
        }
      }
    } catch (e) {
      print('Geofence check error: $e');
    }
  }

  // Handle entering geofence
  Future<void> _onEnterGeofence(double lat, double lng, double distance) async {
    final username = _getUsername?.call() ?? 'geofence';
    
    // Check door status
    final isOpen = _getGarageStatus?.call() ?? false;
    
    if (!isOpen) {
      print('Door CLOSED → Sending OPEN command');
      if (_openGarage != null) {
        await _openGarage!(username);
      } else {
        print('No open command callback registered');
      }
      NotificationService().showInApp(
        title: 'Welcome Home',
        message: 'Door opening',
        icon: Icons.lock_open,
        backgroundColor: Colors.green,
      );
    } else {
      print('Door already OPEN → No action');
      NotificationService().showInApp(
        title: 'Welcome Home',
        message: 'Door opened',
        icon: Icons.lock_open,
        backgroundColor: Colors.blue,
      );
    }
  }

  // Handle exiting geofence
  Future<void> _onExitGeofence(double lat, double lng, double distance) async {
    final username = _getUsername?.call() ?? 'geofence';
    
    // Check door status
    final isOpen = _getGarageStatus?.call() ?? false;
    print('Door status: ${isOpen ? "OPEN" : "CLOSED"}');
    
    if (isOpen) {
      print('Door OPEN → Sending CLOSE command');
      if (_closeGarage != null) {
        await _closeGarage!(username);
      } else {
        print('No close command callback registered');
      }
      NotificationService().showInApp(
        title: 'Goodbye',
        message: 'Door closing',
        icon: Icons.lock,
        backgroundColor: Colors.orange,
      );
    } else {
      print('Door already CLOSED → No action');
      NotificationService().showInApp(
        title: 'Goodbye',
        message: 'Door closed',
        icon: Icons.lock,
        backgroundColor: Colors.blue,
      );
    }
  }

  bool get isRunning => _isServiceRunning;
  bool get isInsideGeofence => _isInsideGeofence;
}
