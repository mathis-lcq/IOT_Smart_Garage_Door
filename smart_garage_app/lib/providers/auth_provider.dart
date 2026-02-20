import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../services/iot_platform_service.dart';
import '../models/garage_user.dart';

class AuthProvider with ChangeNotifier {
  final IotPlatformService _iotService = IotPlatformService();
  bool _isAuthenticated = false;
  String? _currentPin;
  String? _currentUsername;
  bool _isAdmin = false;
  List<GarageUser> _garageUsers = [];
  String? _currentGarageId;

  AuthProvider();

  bool get isAuthenticated => _isAuthenticated;
  String? get currentPin => _currentPin;
  String? get currentUsername => _currentUsername;
  bool get isAdmin => _isAdmin;
  
  // Return all garage users (excluding admin)
  List<GarageUser> get garageUsers {
    return _garageUsers
        .where((user) => user.username.toLowerCase() != 'admin')
        .toList();
  }

  // Set the current garage ID and load its users
  Future<void> setGarageId(String garageId) async {
    if (_currentGarageId != garageId) {
      _garageUsers = [];
      notifyListeners();
    }
    _currentGarageId = garageId;
    await refreshGarageUsersFromApi(garageId);
  }

  Future<void> refreshGarageUsersFromApi(String garageId) async {
    _currentGarageId = garageId;

    final users = await _iotService.getGarageUsers(garageId);
    final uniqueUsers = <GarageUser>[];
    final seenIds = <String>{};
    final seenUsernames = <String>{};

    for (final user in users) {
      final normalizedUsername = user.username.trim().toLowerCase();
      if (seenIds.contains(user.id) || seenUsernames.contains(normalizedUsername)) {
        continue;
      }
      seenIds.add(user.id);
      seenUsernames.add(normalizedUsername);
      uniqueUsers.add(user);
    }

    uniqueUsers.sort((a, b) => a.username.toLowerCase().compareTo(b.username.toLowerCase()));

    _garageUsers = uniqueUsers;
    notifyListeners();
  }

  // Initialize - check if user is already logged in
  Future<void> init() async {
    await _iotService.init();

    final prefs = await SharedPreferences.getInstance();
    _currentPin = prefs.getString('current_pin');
    _isAuthenticated = _iotService.isAuthenticated || _currentPin != null;
    _currentUsername =
        _iotService.username ?? prefs.getString('current_username');
    _isAdmin =
        (_currentUsername?.toLowerCase() == 'admin') || _currentPin == '666666';

    notifyListeners();
  }

  // Load users from backend for the current garage
  Future<void> loadUsersFromBackend() async {
    if (_currentGarageId == null) {
      _garageUsers = [];
      notifyListeners();
      return;
    }

    try {
      await refreshGarageUsersFromApi(_currentGarageId!);
    } catch (e) {
      debugPrint('Failed to load users from backend: $e');
      _garageUsers = [];
      notifyListeners();
      rethrow;
    }
  }

  Future<bool> loginWithPin(String pin) async {
    // Check the format
    if (pin.length != 6 || !RegExp(r'^[0-9]+$').hasMatch(pin)) {
      return false;
    }

    // Primary path: backend PIN-only authentication
    final backendSuccess = await _iotService.loginWithPin(pin: pin);
    if (backendSuccess) {
      _currentPin = pin;
      _currentUsername = _iotService.username;
      _isAuthenticated = true;
      _isAdmin = (_currentUsername?.toLowerCase() == 'admin');

      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('current_pin', pin);
      if (_currentUsername != null) {
        await prefs.setString('current_username', _currentUsername!);
      }

      notifyListeners();
      return true;
    }

    // Backend authentication is required for garage control
    return false;
  }

  Future<bool> addPin(String pin, String username) async {
    if (!_isAdmin || _currentGarageId == null) return false;

    // Check the format
    if (pin.length != 6 || !RegExp(r'^[0-9]+$').hasMatch(pin)) {
      return false;
    }

    // Check if username is empty
    if (username.trim().isEmpty) {
      return false;
    }

    // Check if user already exists
    if (_garageUsers.any((user) => user.username == username)) {
      return false;
    }

    try {
      // Add PIN to backend (this creates the user)
      final success = await _iotService.addPin(
        garageId: _currentGarageId!,
        pin: pin,
        userName: username,
      );

      if (success) {
        // Reload users from backend to get the updated list
        await loadUsersFromBackend();
        return true;
      }
      return false;
    } catch (e) {
      debugPrint('Failed to add PIN: $e');
      return false;
    }
  }

  Future<bool> removeUser(String userId) async {
    if (!_isAdmin || _currentGarageId == null) return false;

    try {
      // Call the new backend endpoint to remove user by ID
      final success = await _iotService.removeUser(
        garageId: _currentGarageId!,
        userId: userId,
      );

      if (success) {
        // Reload users from backend to get the updated list
        await loadUsersFromBackend();
        return true;
      }
      return false;
    } catch (e) {
      debugPrint('Failed to remove user: $e');
      return false;
    }
  }

  Future<void> logout() async {
    await _iotService.logout();

    _currentPin = null;
    _currentUsername = null;
    _isAuthenticated = false;
    _isAdmin = false;

    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('current_pin');
    await prefs.remove('current_username');

    notifyListeners();
  }
}
