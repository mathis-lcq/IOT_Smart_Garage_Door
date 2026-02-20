import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../models/activity_log.dart';
import '../models/authorized_pin.dart';
import '../models/garage_digital_twin.dart';
import '../models/garage_user.dart';

class IotPlatformService {
  static final IotPlatformService _instance = IotPlatformService._internal();
  factory IotPlatformService() => _instance;
  IotPlatformService._internal();

  String _baseUrl = 'http://localhost:5001/api';

  String? _token;
  String? _userId;
  String? _username;
  List<String> _userGarages = [];

  String get baseUrl => _baseUrl;
  bool get isAuthenticated => _token != null && _token!.isNotEmpty;
  String? get userId => _userId;
  String? get username => _username;
  List<String> get userGarages => List.unmodifiable(_userGarages);

  set baseUrl(String url) {
    _baseUrl = url.endsWith('/') ? url.substring(0, url.length - 1) : url;
  }

  Map<String, String> get _headers {
    final headers = <String, String>{'Content-Type': 'application/json'};
    if (isAuthenticated) {
      headers['Authorization'] = 'Bearer $_token';
    }
    return headers;
  }

  Future<bool> _refreshOrInvalidate() async {
    final refreshed = await refreshToken();
    if (refreshed) {
      return true;
    }

    await logout();
    return false;
  }

  Future<http.Response> _getWithAuthRetry(Uri uri) async {
    var response = await http.get(uri, headers: _headers);
    if (response.statusCode != 401) {
      return response;
    }

    final refreshed = await _refreshOrInvalidate();
    if (!refreshed) {
      return response;
    }

    response = await http.get(uri, headers: _headers);
    return response;
  }

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString('jwt_token') ?? prefs.getString('auth_token');
    _userId = prefs.getString('user_id');
    _username = prefs.getString('username');

    final garagesRaw = prefs.getString('user_garages');
    if (garagesRaw != null && garagesRaw.isNotEmpty) {
      try {
        _userGarages = List<String>.from(jsonDecode(garagesRaw));
      } catch (_) {
        _userGarages = [];
      }
    }
  }

  Future<void> _saveSession() async {
    final prefs = await SharedPreferences.getInstance();

    if (_token != null) {
      await prefs.setString('jwt_token', _token!);
    } else {
      await prefs.remove('jwt_token');
    }

    if (_userId != null) {
      await prefs.setString('user_id', _userId!);
    } else {
      await prefs.remove('user_id');
    }

    if (_username != null) {
      await prefs.setString('username', _username!);
    } else {
      await prefs.remove('username');
    }

    await prefs.setString('user_garages', jsonEncode(_userGarages));
  }

  Future<bool> register({required String username, required String pin}) async {
    final response = await http.post(
      Uri.parse('$_baseUrl/garage/auth/register'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'pin': pin}),
    );

    return response.statusCode == 201;
  }

  Future<bool> login({required String username, required String pin}) async {
    final response = await http.post(
      Uri.parse('$_baseUrl/garage/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'username': username, 'pin': pin}),
    );

    if (response.statusCode != 200) {
      return false;
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    _token = data['token'] as String?;
    _userId = data['user_id'] as String?;
    _username = data['username'] as String?;

    final garages = data['garages'];
    if (garages is List) {
      _userGarages = garages.map((e) => e.toString()).toList();
    }

    await _saveSession();
    return true;
  }

  Future<bool> loginWithPin({required String pin}) async {
    final response = await http.post(
      Uri.parse('$_baseUrl/garage/auth/login-pin'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'pin': pin}),
    );

    if (response.statusCode != 200) {
      return false;
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    _token = data['token'] as String?;
    _userId = data['user_id'] as String?;
    _username = data['username'] as String?;

    final garages = data['garages'];
    if (garages is List) {
      _userGarages = garages.map((e) => e.toString()).toList();
    }

    await _saveSession();
    return true;
  }

  Future<bool> refreshToken() async {
    if (!isAuthenticated) return false;

    final response = await http.post(
      Uri.parse('$_baseUrl/garage/auth/refresh'),
      headers: _headers,
    );

    if (response.statusCode != 200) {
      return false;
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final newToken = data['token'] as String?;
    if (newToken == null || newToken.isEmpty) {
      return false;
    }

    _token = newToken;
    await _saveSession();
    return true;
  }

  Future<void> logout() async {
    _token = null;
    _userId = null;
    _username = null;
    _userGarages = [];
    await _saveSession();
  }

  Future<Map<String, dynamic>> createGarage({
    required String name,
    required String location,
    String? ownerId,
    String? description,
    String garageType = 'residential',
    bool geofenceEnabled = false,
    bool autoCloseEnabled = true,
    int autoCloseDelay = 300,
    String? deviceId,
  }) async {
    if (!isAuthenticated) {
      throw Exception('Not authenticated. Please login first.');
    }

    final body = <String, dynamic>{
      'name': name,
      'location': location,
      'description': description,
      'garage_type': garageType,
      'geofence_enabled': geofenceEnabled,
      'auto_close_enabled': autoCloseEnabled,
      'auto_close_delay': autoCloseDelay,
      if (ownerId != null) 'owner_id': ownerId,
      if (deviceId != null) 'device_id': deviceId,
    };

    final response = await http.post(
      Uri.parse('$_baseUrl/garage/create'),
      headers: _headers,
      body: jsonEncode(body),
    );

    if (response.statusCode != 201) {
      if (response.statusCode == 401) {
        throw Exception('Unauthorized. Please login again.');
      }
      throw Exception('Failed to create garage: ${response.body}');
    }

    final result = jsonDecode(response.body) as Map<String, dynamic>;
    final garageId = (result['garage_id'] ?? result['dr_id'])?.toString();

    if (garageId != null &&
        garageId.isNotEmpty &&
        !_userGarages.contains(garageId)) {
      _userGarages.add(garageId);
      await _saveSession();
    }

    return result;
  }

  Future<GarageDigitalTwin?> getGarage(String garageId) async {
    final response = await _getWithAuthRetry(
      Uri.parse('$_baseUrl/garage/$garageId'),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return GarageDigitalTwin.fromJson(data);
    }

    if (response.statusCode == 404) return null;
    if (response.statusCode == 401) {
      throw Exception('Unauthorized. Please login again.');
    }
    throw Exception('Failed to get garage: ${response.body}');
  }

  Future<Map<String, dynamic>> getGarageStatus(String garageId) async {
    final statusResponse = await _getWithAuthRetry(
      Uri.parse('$_baseUrl/garage/$garageId/status'),
    );

    if (statusResponse.statusCode == 200) {
      return jsonDecode(statusResponse.body) as Map<String, dynamic>;
    }

    if (statusResponse.statusCode == 401) {
      throw Exception('Unauthorized. Please login again.');
    }

    final garage = await getGarage(garageId);
    if (garage == null) {
      throw Exception('Garage not found');
    }

    return {
      'door_status': garage.data.doorStatus,
      'updated_at': garage.metadata.updatedAt.toIso8601String(),
    };
  }

  Future<bool> sendCommand({
    required String garageId,
    required String command,
    String? userId,
    Map<String, dynamic>? additionalData,
  }) async {
    if (!isAuthenticated) {
      throw Exception('Not authenticated. Please login first.');
    }

    final body = <String, dynamic>{
      'command': command,
      if (userId != null) 'user_id': userId,
      ...?additionalData,
    };

    final response = await http.post(
      Uri.parse('$_baseUrl/garage/$garageId/command'),
      headers: _headers,
      body: jsonEncode(body),
    );

    if (response.statusCode == 200) return true;
    if (response.statusCode == 401) {
      throw Exception('Unauthorized. Please login again.');
    }
    if (response.statusCode == 403) {
      throw Exception('Access denied to this garage.');
    }

    return false;
  }

  Future<bool> openDoor(String garageId, {String? userId}) {
    return sendCommand(
      garageId: garageId,
      command: 'open_door',
      userId: userId,
    );
  }

  Future<bool> closeDoor(String garageId, {String? userId}) {
    return sendCommand(
      garageId: garageId,
      command: 'close_door',
      userId: userId,
    );
  }

  Future<List<AuthorizedPin>> getAuthorizedPins(String garageId) async {
    final response = await http.get(
      Uri.parse('$_baseUrl/garage/$garageId/pins'),
      headers: _headers,
    );

    if (response.statusCode != 200) {
      throw Exception('Failed to get PINs: ${response.body}');
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final pins = data['pins'] as List?;
    if (pins == null) return [];
    
    return pins.map((pin) {
      if (pin is Map<String, dynamic>) {
        return AuthorizedPin.fromJson(pin);
      } else {
        // Handle old format (just hash string) for backward compatibility
        return AuthorizedPin(
          pinHash: pin.toString(),
          username: 'Unknown',
        );
      }
    }).toList();
  }

  Future<bool> addPin({
    required String garageId,
    required String pin,
    required String userName,
    String? adminId,
  }) async {
    final response = await http.post(
      Uri.parse('$_baseUrl/garage/$garageId/pins'),
      headers: _headers,
      body: jsonEncode({
        'pin': pin,
        'user_name': userName,
        if (adminId != null) 'admin_id': adminId,
      }),
    );

    return response.statusCode == 201 || response.statusCode == 200;
  }

  Future<bool> removePin({
    required String garageId,
    required String pinHash,
    String? adminId,
  }) async {
    final uri = Uri.parse('$_baseUrl/garage/$garageId/pins/$pinHash');
    final uriWithParams = adminId != null
        ? uri.replace(queryParameters: {'admin_id': adminId})
        : uri;

    final response = await http.delete(uriWithParams, headers: _headers);

    return response.statusCode == 200;
  }

  Future<bool> removeUser({
    required String garageId,
    required String userId,
  }) async {
    final response = await http.delete(
      Uri.parse('$_baseUrl/garage/$garageId/users/$userId'),
      headers: _headers,
    );

    return response.statusCode == 200;
  }

  Future<List<GarageUser>> getGarageUsers(String garageId) async {
    final response = await http.get(
      Uri.parse('$_baseUrl/garage/$garageId/users'),
      headers: _headers,
    );

    if (response.statusCode != 200) {
      throw Exception('Failed to get garage users: ${response.body}');
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final users = data['users'] as List?;
    if (users == null) return [];
    
    return users.map((user) => GarageUser.fromJson(user)).toList();
  }

  Future<List<ActivityLog>> getActivityLogs({
    required String garageId,
    int? limit,
    String? eventType,
  }) async {
    var uri = Uri.parse('$_baseUrl/garage/$garageId/activity-logs');

    final queryParams = <String, String>{
      if (limit != null) 'limit': limit.toString(),
      if (eventType != null) 'event_type': eventType,
    };

    if (queryParams.isNotEmpty) {
      uri = uri.replace(queryParameters: queryParams);
    }

    final response = await http.get(uri, headers: _headers);

    if (response.statusCode != 200) {
      throw Exception('Failed to get activity logs: ${response.body}');
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final logs = data['activity_logs'] as List? ?? const [];

    return logs.map((log) {
      final map = Map<String, dynamic>.from(log as Map);
      return ActivityLog.fromJson({
        'id': map['id'] ?? '',
        'message': map['details'] ?? map['message'] ?? '',
        'source': map['user_id'] ?? map['source'] ?? 'unknown',
        'type': map['event_type'] ?? map['type'] ?? 'manual',
        'timestamp': map['timestamp'],
      });
    }).toList();
  }

  Future<List<GarageDigitalTwin>> getGaragesByOwner(String ownerId) async {
    final response = await http.get(
      Uri.parse('$_baseUrl/garage/owner/$ownerId'),
      headers: _headers,
    );

    if (response.statusCode != 200) {
      throw Exception('Failed to get garages: ${response.body}');
    }

    final data = jsonDecode(response.body) as Map<String, dynamic>;
    final garages = data['garages'] as List? ?? const [];

    return garages
        .map(
          (garage) => GarageDigitalTwin.fromJson(
            Map<String, dynamic>.from(garage as Map),
          ),
        )
        .toList();
  }

  Future<bool> toggleGeofence(String garageId, bool enabled) async {
    final response = await http.put(
      Uri.parse('$_baseUrl/garage/$garageId/geofence'),
      headers: _headers,
      body: jsonEncode({'enabled': enabled}),
    );

    if (response.statusCode != 200) {
      throw Exception('Failed to toggle geofence: ${response.body}');
    }

    return true;
  }
}
