import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../config/app_config.dart';
import '../models/activity_log.dart';
import '../models/garage_digital_twin.dart';
import '../models/garage_status.dart';
import '../services/database_service.dart';
import '../services/iot_platform_service.dart';

class GarageProvider with ChangeNotifier {
  final IotPlatformService _iotService = IotPlatformService();
  final DatabaseService _dbService = DatabaseService();

  static const String _forcedGarageId = '69960a13c4ca69e57542695c';

  GarageDigitalTwin? _garage;
  String? _garageId;

  GarageStatus? _status;
  List<ActivityLog> _logs = [];
  bool _isLoading = false;
  Timer? _refreshTimer;

  GarageDigitalTwin? get garage => _garage;
  String? get garageId => _garageId;
  GarageStatus? get status => _status;
  List<ActivityLog> get logs => List.unmodifiable(_logs);
  bool get isLoading => _isLoading;
  bool get isAuthenticated => _iotService.isAuthenticated;

  Future<void> init() async {
    await _iotService.init();
    await _loadLogsFromDatabase();

    if (AppConfig.useIotPlatform && _iotService.isAuthenticated) {
      await _ensureGarageSelected();
    }

    startAutoRefresh();
  }

  Future<void> onAuthenticated() async {
    await _iotService.init();
    await _ensureGarageSelected();
    await syncFromPlatform();
    startAutoRefresh();
  }

  Future<bool> login({required String username, required String pin}) async {
    _isLoading = true;
    notifyListeners();

    try {
      final success = await _iotService.login(username: username, pin: pin);
      if (success) {
        final prefs = await SharedPreferences.getInstance();
        final savedGarageId = prefs.getString('garage_id');
        if (savedGarageId != null && savedGarageId.isNotEmpty) {
          await initializeGarage(existingGarageId: savedGarageId);
        }
      }
      return success;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> logout() async {
    await _iotService.logout();

    _garage = null;
    _garageId = null;
    _status = null;
    _logs = [];

    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('garage_id');

    stopAutoRefresh();
    notifyListeners();
  }

  Future<bool> initializeGarage({
    String? existingGarageId,
    String? name,
    String? location,
    String? ownerId,
  }) async {
    if (!_iotService.isAuthenticated) {
      return false;
    }

    _isLoading = true;
    notifyListeners();

    try {
      final prefs = await SharedPreferences.getInstance();

      if (existingGarageId != null && existingGarageId.isNotEmpty) {
        _garage = await _iotService.getGarage(existingGarageId);
        if (_garage == null) {
          return false;
        }

        _garageId = existingGarageId;
        await prefs.setString('garage_id', _garageId!);
        _updateStatusFromGarage();
        await _syncActivityLogsFromPlatform();
        return true;
      }

      if (name != null && location != null) {
        final result = await _iotService.createGarage(
          name: name,
          location: location,
          ownerId: ownerId,
        );

        _garageId = (result['garage_id'] ?? result['dr_id'])?.toString();
        if (_garageId == null || _garageId!.isEmpty) {
          return false;
        }

        await prefs.setString('garage_id', _garageId!);
        _garage = await _iotService.getGarage(_garageId!);
        if (_garage == null) {
          return false;
        }

        _updateStatusFromGarage();
        await _syncActivityLogsFromPlatform();
        return true;
      }

      return false;
    } catch (_) {
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  void startAutoRefresh() {
    _refreshTimer?.cancel();
    _refreshTimer = Timer.periodic(
      const Duration(seconds: 5),
      (_) => syncFromPlatform(),
    );
  }

  void stopAutoRefresh() {
    _refreshTimer?.cancel();
    _refreshTimer = null;
  }

  Future<void> refreshStatus() async {
    await syncFromPlatform();
  }

  Future<void> syncFromPlatform() async {
    if (!_iotService.isAuthenticated) {
      return;
    }

    final hasGarage = await _ensureGarageSelected();
    if (!hasGarage || _garageId == null || _garageId!.isEmpty) {
      _status = null;
      _garage = null;
      _logs = [];
      notifyListeners();
      return;
    }

    try {
      final updatedGarage = await _iotService.getGarage(_garageId!);
      if (updatedGarage != null) {
        _garage = updatedGarage;
        _updateStatusFromGarage();
      }
      await _syncActivityLogsFromPlatform();
      notifyListeners();
    } catch (e) {
      // Log error but keep UI stable on transient API/network errors
      debugPrint('Error syncing from platform: $e');
    }
  }

  Future<bool> openGarage({String username = 'unknown'}) async {
    if (!_iotService.isAuthenticated) {
      print('Cannot open garage: not authenticated');
      return false;
    }

    final hasGarage = await _ensureGarageSelected();
    if (!hasGarage || _garageId == null) {
      print('Cannot open garage: no garage selected');
      return false;
    }

    _isLoading = true;
    notifyListeners();

    try {
      final success = await _iotService.openDoor(_garageId!, userId: username);
      if (success) {
        await syncFromPlatform();
      }
      return success;
    } catch (_) {
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<bool> closeGarage({String username = 'unknown'}) async {
    if (!_iotService.isAuthenticated) {
      print('Cannot close garage: not authenticated');
      return false;
    }

    final hasGarage = await _ensureGarageSelected();
    if (!hasGarage || _garageId == null) {
      print('Cannot close garage: no garage selected');
      return false;
    }

    _isLoading = true;
    notifyListeners();

    try {
      final success = await _iotService.closeDoor(_garageId!, userId: username);
      if (success) {
        await syncFromPlatform();
      }
      return success;
    } catch (_) {
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> _loadLogsFromDatabase() async {
    try {
      _logs = await _dbService.getAllLogs(limit: 50);
    } catch (_) {
      _logs = [];
    }
  }

  Future<GarageDigitalTwin?> _safeGetGarage(String garageId) async {
    try {
      return await _iotService.getGarage(garageId);
    } catch (_) {
      return null;
    }
  }

  void _updateStatusFromGarage() {
    if (_garage == null) return;

    _status = GarageStatus(
      status: _garage!.data.doorStatus,
      lastUpdated: _garage!.metadata.updatedAt,
    );
  }

  Future<void> _syncActivityLogsFromPlatform() async {
    if (_garageId == null ||
        _garageId!.isEmpty ||
        !_iotService.isAuthenticated) {
      return;
    }

    try {
      final platformLogs = await _iotService.getActivityLogs(
        garageId: _garageId!,
        limit: 50,
      );

      _logs = platformLogs;
      await _dbService.clearAllLogs();
      for (final log in _logs) {
        await _dbService.insertLog(log);
      }
    } catch (e) {
      // Keep existing logs if platform sync fails
      debugPrint('Error syncing activity logs: $e');
    }
  }

  Future<bool> _ensureGarageSelected() async {
    if (!_iotService.isAuthenticated) {
      return false;
    }

    if (_garageId != null && _garageId!.isNotEmpty) {
      return true;
    }

    final prefs = await SharedPreferences.getInstance();

    // 1) Force a specific garage first (requested runtime target)
    final forcedGarage = await _safeGetGarage(_forcedGarageId);
    if (forcedGarage != null) {
      _garageId = _forcedGarageId;
      _garage = forcedGarage;
      _updateStatusFromGarage();
      await prefs.setString('garage_id', _forcedGarageId);
      return true;
    }

    // 2) Previously saved garage
    final savedGarageId = prefs.getString('garage_id');
    if (savedGarageId != null && savedGarageId.isNotEmpty) {
      final garage = await _safeGetGarage(savedGarageId);
      if (garage != null) {
        _garageId = savedGarageId;
        _garage = garage;
        _updateStatusFromGarage();
        return true;
      }
      await prefs.remove('garage_id');
    }

    // 3) Garage IDs in JWT payload
    for (final candidateId in _iotService.userGarages) {
      if (candidateId.isEmpty) continue;
      final garage = await _safeGetGarage(candidateId);
      if (garage != null) {
        _garageId = candidateId;
        _garage = garage;
        _updateStatusFromGarage();
        await prefs.setString('garage_id', candidateId);
        return true;
      }
    }

    // 4) Fallback: lookup by owner
    final ownerId = _iotService.userId;
    if (ownerId != null && ownerId.isNotEmpty) {
      final ownerGarages = await _iotService.getGaragesByOwner(ownerId);
      if (ownerGarages.isNotEmpty) {
        _garage = ownerGarages.first;
        _garageId = ownerGarages.first.id;
        _updateStatusFromGarage();
        await prefs.setString('garage_id', _garageId!);
        return true;
      }
    }

    return false;
  }

  @override
  void dispose() {
    stopAutoRefresh();
    super.dispose();
  }
}
