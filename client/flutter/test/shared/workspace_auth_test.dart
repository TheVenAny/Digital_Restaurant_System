import 'dart:convert';

import 'package:digital_restaurant_system/shared/auth/auth.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final now = DateTime.utc(2026, 11, 19, 18);
  final authenticator = JwtClaimWorkspaceAuthenticator(now: () => now);

  test('accepts matching role and location claims', () async {
    final session = await authenticator.authenticate(
      role: WorkspaceRole.staff,
      locationId: 'restaurant-1',
      accessToken: _token({
        'sub': 'staff-123',
        'exp': now.add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000,
        'roles': ['staff'],
        'locationIds': ['restaurant-1'],
      }),
    );

    expect(session.subject, 'staff-123');
    expect(session.role, WorkspaceRole.staff);
    expect(session.locationId, 'restaurant-1');
    expect(session.accessToken, isNotEmpty);
  });

  test('reads nested location grants', () async {
    final session = await authenticator.authenticate(
      role: WorkspaceRole.manager,
      locationId: 'truck-1',
      accessToken: _token({
        'sub': 'manager-123',
        'exp': now.add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000,
        'role': 'manager',
        'locationGrants': [
          {'locationId': 'truck-1', 'role': 'manager'},
        ],
      }),
    );

    expect(session.role, WorkspaceRole.manager);
    expect(session.locationId, 'truck-1');
  });

  test('rejects the wrong role', () async {
    expect(
      () => authenticator.authenticate(
        role: WorkspaceRole.manager,
        locationId: 'restaurant-1',
        accessToken: _token({
          'sub': 'staff-123',
          'exp':
              now.add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000,
          'role': 'staff',
          'locationIds': ['restaurant-1'],
        }),
      ),
      throwsA(
        isA<WorkspaceAuthenticationException>().having(
          (error) => error.message,
          'message',
          contains('manager role'),
        ),
      ),
    );
  });

  test('rejects an unassigned location', () async {
    expect(
      () => authenticator.authenticate(
        role: WorkspaceRole.staff,
        locationId: 'restaurant-2',
        accessToken: _token({
          'sub': 'staff-123',
          'exp':
              now.add(const Duration(hours: 1)).millisecondsSinceEpoch ~/ 1000,
          'role': 'staff',
          'locationIds': ['restaurant-1'],
        }),
      ),
      throwsA(
        isA<WorkspaceAuthenticationException>().having(
          (error) => error.message,
          'message',
          contains('not assigned'),
        ),
      ),
    );
  });

  test('rejects expired tokens', () async {
    expect(
      () => authenticator.authenticate(
        role: WorkspaceRole.staff,
        locationId: 'restaurant-1',
        accessToken: _token({
          'sub': 'staff-123',
          'exp':
              now.subtract(const Duration(seconds: 1)).millisecondsSinceEpoch ~/
              1000,
          'role': 'staff',
          'locationIds': ['restaurant-1'],
        }),
      ),
      throwsA(
        isA<WorkspaceAuthenticationException>().having(
          (error) => error.message,
          'message',
          contains('expired'),
        ),
      ),
    );
  });
}

String _token(Map<String, Object?> payload) {
  String encode(Object value) =>
      base64Url.encode(utf8.encode(jsonEncode(value))).replaceAll('=', '');
  return '${encode({'alg': 'HS256', 'typ': 'JWT'})}.${encode(payload)}.signature';
}
