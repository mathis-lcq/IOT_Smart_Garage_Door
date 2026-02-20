class GarageUser {
  final String id;
  final String username;
  final DateTime? createdAt;
  final DateTime? lastLogin;

  GarageUser({
    required this.id,
    required this.username,
    this.createdAt,
    this.lastLogin,
  });

  factory GarageUser.fromJson(Map<String, dynamic> json) {
    return GarageUser(
      id: json['_id'] as String,
      username: json['username'] as String,
      createdAt: json['created_at'] != null 
          ? DateTime.parse(json['created_at']).toLocal()
          : null,
      lastLogin: json['last_login'] != null 
          ? DateTime.parse(json['last_login']).toLocal()
          : null,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      '_id': id,
      'username': username,
      if (createdAt != null) 'created_at': createdAt!.toIso8601String(),
      if (lastLogin != null) 'last_login': lastLogin!.toIso8601String(),
    };
  }
}
