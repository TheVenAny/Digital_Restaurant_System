import 'dart:convert';

enum WorkspaceRole {
  staff('staff', 'Staff'),
  manager('manager', 'Manager');

  const WorkspaceRole(this.claimValue, this.label);

  final String claimValue;
  final String label;
}

final class WorkspaceSession {
  const WorkspaceSession({
    required this.subject,
    required this.role,
    required this.locationId,
    required this.accessToken,
  });

  final String subject;
  final WorkspaceRole role;
  final String locationId;
  final String accessToken;
}

final class WorkspaceAuthenticationException implements Exception {
  const WorkspaceAuthenticationException(this.message);

  final String message;

  @override
  String toString() => message;
}

abstract interface class WorkspaceAuthenticator {
  Future<WorkspaceSession> authenticate({
    required WorkspaceRole role,
    required String locationId,
    required String accessToken,
  });
}

/// Performs client-side entry checks from JWT claims.
///
/// This deliberately does not treat decoded claims as authorization. Protected
/// API calls still send the bearer token so the backend can verify its
/// signature and re-read the user's current location grants.
final class JwtClaimWorkspaceAuthenticator implements WorkspaceAuthenticator {
  const JwtClaimWorkspaceAuthenticator({DateTime Function()? now}) : _now = now;

  final DateTime Function()? _now;

  @override
  Future<WorkspaceSession> authenticate({
    required WorkspaceRole role,
    required String locationId,
    required String accessToken,
  }) async {
    final token = accessToken.trim();
    final location = locationId.trim();
    if (token.isEmpty) {
      throw const WorkspaceAuthenticationException(
        'Enter the access token issued by the configured identity provider.',
      );
    }
    if (location.isEmpty) {
      throw const WorkspaceAuthenticationException(
        'Enter an assigned location identifier.',
      );
    }

    final claims = _decodeClaims(token);
    final subject = claims['sub'];
    if (subject is! String || subject.trim().isEmpty) {
      throw const WorkspaceAuthenticationException(
        'The access token does not identify a staff account.',
      );
    }

    final expiresAt = claims['exp'];
    if (expiresAt is! num) {
      throw const WorkspaceAuthenticationException(
        'The access token is missing its expiration time.',
      );
    }
    final now = (_now?.call() ?? DateTime.now()).toUtc();
    final expiration = DateTime.fromMillisecondsSinceEpoch(
      expiresAt.toInt() * 1000,
      isUtc: true,
    );
    if (!expiration.isAfter(now)) {
      throw const WorkspaceAuthenticationException(
        'The access token has expired. Sign in again.',
      );
    }

    final roles = _claimStrings(claims, const ['role', 'roles']);
    final locations = _locationClaims(claims);
    if (!roles.contains(role.claimValue)) {
      throw WorkspaceAuthenticationException(
        'This account is not assigned the ${role.label.toLowerCase()} role.',
      );
    }
    if (!locations.contains(location.toLowerCase())) {
      throw const WorkspaceAuthenticationException(
        'This account is not assigned to the requested location.',
      );
    }

    return WorkspaceSession(
      subject: subject.trim(),
      role: role,
      locationId: location,
      accessToken: token,
    );
  }

  Map<String, Object?> _decodeClaims(String token) {
    final segments = token.split('.');
    if (segments.length != 3) {
      throw const WorkspaceAuthenticationException(
        'The access token is not a valid JWT.',
      );
    }
    try {
      final normalized = base64Url.normalize(segments[1]);
      final decoded = jsonDecode(utf8.decode(base64Url.decode(normalized)));
      if (decoded is! Map) throw const FormatException();
      return Map<String, Object?>.from(decoded);
    } on Object {
      throw const WorkspaceAuthenticationException(
        'The access token payload could not be read.',
      );
    }
  }

  Set<String> _locationClaims(Map<String, Object?> claims) {
    final locations = _claimStrings(claims, const [
      'locationId',
      'locationIds',
      'location_id',
      'location_ids',
      'locations',
    ]);
    final grants = claims['locationGrants'] ?? claims['location_grants'];
    if (grants is List) {
      for (final grant in grants) {
        if (grant is Map) {
          final value = grant['locationId'] ?? grant['location_id'];
          if (value is String && value.trim().isNotEmpty) {
            locations.add(value.trim().toLowerCase());
          }
        }
      }
    }
    return locations;
  }

  Set<String> _claimStrings(Map<String, Object?> claims, List<String> keys) {
    final values = <String>{};
    for (final key in keys) {
      final value = claims[key];
      if (value is String) {
        for (final item in value.split(RegExp(r'[ ,]+'))) {
          if (item.trim().isNotEmpty) values.add(item.trim().toLowerCase());
        }
      } else if (value is List) {
        for (final item in value.whereType<String>()) {
          if (item.trim().isNotEmpty) values.add(item.trim().toLowerCase());
        }
      }
    }
    return values;
  }
}
