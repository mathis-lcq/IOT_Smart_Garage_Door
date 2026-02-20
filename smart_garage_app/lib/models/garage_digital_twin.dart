class GarageDigitalTwin {
  final String id;
  final String type;
  final GarageProfile profile;
  final GarageMetadata metadata;
  final GarageData data;

  GarageDigitalTwin({
    required this.id,
    required this.type,
    required this.profile,
    required this.metadata,
    required this.data,
  });

  factory GarageDigitalTwin.fromJson(Map<String, dynamic> json) {
    return GarageDigitalTwin(
      id: json['_id'] ?? '',
      type: json['type'] ?? 'smart_garage',
      profile: GarageProfile.fromJson(json['profile'] ?? {}),
      metadata: GarageMetadata.fromJson(json['metadata'] ?? {}),
      data: GarageData.fromJson(json['data'] ?? {}),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      '_id': id,
      'type': type,
      'profile': profile.toJson(),
      'metadata': metadata.toJson(),
      'data': data.toJson(),
    };
  }
}

class GarageProfile {
  final String name;
  final String description;
  final String location;
  final String garageType;
  final DateTime? installationDate;
  final String hardwareVersion;
  final String firmwareVersion;

  GarageProfile({
    required this.name,
    required this.description,
    required this.location,
    required this.garageType,
    this.installationDate,
    required this.hardwareVersion,
    required this.firmwareVersion,
  });

  factory GarageProfile.fromJson(Map<String, dynamic> json) {
    return GarageProfile(
      name: json['name'] ?? '',
      description: json['description'] ?? '',
      location: json['location'] ?? '',
      garageType: json['garage_type'] ?? 'residential',
      installationDate: json['installation_date'] != null
          ? DateTime.parse(json['installation_date']).toLocal()
          : null,
      hardwareVersion: json['hardware_version'] ?? 'v1.0',
      firmwareVersion: json['firmware_version'] ?? '1.0.0',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'name': name,
      'description': description,
      'location': location,
      'garage_type': garageType,
      'installation_date': installationDate?.toIso8601String(),
      'hardware_version': hardwareVersion,
      'firmware_version': firmwareVersion,
    };
  }
}

class GarageMetadata {
  final String ownerId;
  final DateTime createdAt;
  final DateTime updatedAt;
  final DateTime? lastCommandAt;
  final String status;

  GarageMetadata({
    required this.ownerId,
    required this.createdAt,
    required this.updatedAt,
    this.lastCommandAt,
    required this.status,
  });

  factory GarageMetadata.fromJson(Map<String, dynamic> json) {
    return GarageMetadata(
      ownerId: json['owner_id'] ?? '',
      createdAt: json['created_at'] != null
          ? DateTime.parse(json['created_at']).toLocal()
          : DateTime.now(),
      updatedAt: json['updated_at'] != null
          ? DateTime.parse(json['updated_at']).toLocal()
          : DateTime.now(),
      lastCommandAt: json['last_command_at'] != null
          ? DateTime.parse(json['last_command_at']).toLocal()
          : null,
      status: json['status'] ?? 'active',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'owner_id': ownerId,
      'created_at': createdAt.toIso8601String(),
      'updated_at': updatedAt.toIso8601String(),
      'last_command_at': lastCommandAt?.toIso8601String(),
      'status': status,
    };
  }

  bool get isActive => status == 'active';
  bool get isInactive => status == 'inactive';
  bool get inMaintenance => status == 'maintenance';
  bool get hasError => status == 'error';
}

class GarageData {
  final String doorStatus;
  final DateTime? lastOpenedAt;
  final DateTime? lastClosedAt;
  final List<Map<String, dynamic>> activityLogs;
  final List<String> authorizedPins;
  final bool geofenceEnabled;
  final bool autoCloseEnabled;
  final int autoCloseDelay;

  GarageData({
    required this.doorStatus,
    this.lastOpenedAt,
    this.lastClosedAt,
    required this.activityLogs,
    required this.authorizedPins,
    required this.geofenceEnabled,
    required this.autoCloseEnabled,
    required this.autoCloseDelay,
  });

  factory GarageData.fromJson(Map<String, dynamic> json) {
    // Handle authorized_pins - support both old format (list of strings) and new format (list of objects)
    List<String> parsedPins = [];
    if (json['authorized_pins'] != null) {
      final pins = json['authorized_pins'] as List;
      for (var pin in pins) {
        if (pin is String) {
          // Old format: just the hash
          parsedPins.add(pin);
        } else if (pin is Map) {
          // New format: object with pin_hash, username, pin
          parsedPins.add(pin['pin_hash']?.toString() ?? '');
        }
      }
    }

    return GarageData(
      doorStatus: json['door_status'] ?? 'closed',
      lastOpenedAt: json['last_opened_at'] != null
          ? DateTime.parse(json['last_opened_at']).toLocal()
          : null,
      lastClosedAt: json['last_closed_at'] != null
          ? DateTime.parse(json['last_closed_at']).toLocal()
          : null,
      activityLogs: json['activity_logs'] != null
          ? List<Map<String, dynamic>>.from(json['activity_logs'])
          : [],
      authorizedPins: parsedPins,
      geofenceEnabled: json['geofence_enabled'] ?? false,
      autoCloseEnabled: json['auto_close_enabled'] ?? true,
      autoCloseDelay: json['auto_close_delay'] ?? 300,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'door_status': doorStatus,
      'last_opened_at': lastOpenedAt?.toIso8601String(),
      'last_closed_at': lastClosedAt?.toIso8601String(),
      'activity_logs': activityLogs,
      'authorized_pins': authorizedPins,
      'geofence_enabled': geofenceEnabled,
      'auto_close_enabled': autoCloseEnabled,
      'auto_close_delay': autoCloseDelay,
    };
  }

  // Convenience getters
  bool get isOpen => doorStatus == 'open';
  bool get isClosed => doorStatus == 'closed';
  bool get isOpening => doorStatus == 'opening';
  bool get isClosing => doorStatus == 'closing';
  bool get isStopped => doorStatus == 'stopped';
  bool get hasError => doorStatus == 'error';
  bool get isMoving => isOpening || isClosing;

  // Create a copy with updated values
  GarageData copyWith({
    String? doorStatus,
    DateTime? lastOpenedAt,
    DateTime? lastClosedAt,
    List<Map<String, dynamic>>? activityLogs,
    List<String>? authorizedPins,
    bool? geofenceEnabled,
    bool? autoCloseEnabled,
    int? autoCloseDelay,
  }) {
    return GarageData(
      doorStatus: doorStatus ?? this.doorStatus,
      lastOpenedAt: lastOpenedAt ?? this.lastOpenedAt,
      lastClosedAt: lastClosedAt ?? this.lastClosedAt,
      activityLogs: activityLogs ?? this.activityLogs,
      authorizedPins: authorizedPins ?? this.authorizedPins,
      geofenceEnabled: geofenceEnabled ?? this.geofenceEnabled,
      autoCloseEnabled: autoCloseEnabled ?? this.autoCloseEnabled,
      autoCloseDelay: autoCloseDelay ?? this.autoCloseDelay,
    );
  }
}
