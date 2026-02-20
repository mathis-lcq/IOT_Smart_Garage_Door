class AppConfig {
  // IoT Platform Configuration
  static const String iotPlatformUrl = 'http://localhost:5001/api';
  // For iOS simulator (use your Mac's IP)
  // static const String iotPlatformUrl = 'http://192.168.1.X:5001/api';
  
  static const bool useIotPlatform = true; // Toggle IoT Platform integration
  
  // Geofencing Configuration
  static const double garageLatitude = 37.785834; // Change to your garage location
  static const double garageLongitude = -122.406417;
  static const double geofenceRadius = 100.0; // meters
  
  // App Settings
  static const String appName = 'Smart Garage';
  static const String appVersion = '2.0.0';
  
  // Default Garage Configuration (for first setup)
  static const String defaultGarageName = 'My Smart Garage';
  static const String defaultGarageLocation = 'Home';
}
