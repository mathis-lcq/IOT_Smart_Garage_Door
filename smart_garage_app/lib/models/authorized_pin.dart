class AuthorizedPin {
  final String pinHash;
  final String username;
  final String? pin;

  AuthorizedPin({
    required this.pinHash,
    required this.username,
    this.pin,
  });

  factory AuthorizedPin.fromJson(Map<String, dynamic> json) {
    return AuthorizedPin(
      pinHash: json['pin_hash'] as String,
      username: json['username'] as String,
      pin: json['pin'] as String?,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'pin_hash': pinHash,
      'username': username,
      if (pin != null) 'pin': pin,
    };
  }
}
