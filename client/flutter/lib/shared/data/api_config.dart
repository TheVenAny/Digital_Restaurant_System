/// Runtime configuration for the REST and WebSocket API transports.
final class ApiConfig {
  factory ApiConfig({
    required Uri baseUri,
    Duration requestTimeout = const Duration(seconds: 15),
    Duration reconnectInitialDelay = const Duration(seconds: 1),
    Duration reconnectMaxDelay = const Duration(seconds: 30),
  }) {
    if (!baseUri.hasScheme || !baseUri.hasAuthority) {
      throw ArgumentError.value(baseUri, 'baseUri', 'must be absolute');
    }
    if (baseUri.scheme != 'http' && baseUri.scheme != 'https') {
      throw ArgumentError.value(baseUri, 'baseUri', 'must use http or https');
    }
    if (baseUri.hasQuery || baseUri.hasFragment) {
      throw ArgumentError.value(
        baseUri,
        'baseUri',
        'must not contain a query or fragment',
      );
    }
    if (requestTimeout <= Duration.zero) {
      throw ArgumentError.value(
        requestTimeout,
        'requestTimeout',
        'must be positive',
      );
    }
    if (reconnectInitialDelay <= Duration.zero) {
      throw ArgumentError.value(
        reconnectInitialDelay,
        'reconnectInitialDelay',
        'must be positive',
      );
    }
    if (reconnectMaxDelay < reconnectInitialDelay) {
      throw ArgumentError.value(
        reconnectMaxDelay,
        'reconnectMaxDelay',
        'must not be shorter than reconnectInitialDelay',
      );
    }

    return ApiConfig._(
      baseUri: baseUri,
      requestTimeout: requestTimeout,
      reconnectInitialDelay: reconnectInitialDelay,
      reconnectMaxDelay: reconnectMaxDelay,
    );
  }

  const ApiConfig._({
    required this.baseUri,
    required this.requestTimeout,
    required this.reconnectInitialDelay,
    required this.reconnectMaxDelay,
  });

  /// Creates configuration from `--dart-define=API_BASE_URL=...`.
  factory ApiConfig.fromEnvironment() {
    // Point to server on 8001 which has the schema transformation implemented
    const baseUrl = String.fromEnvironment(
      'API_BASE_URL',
      defaultValue: 'http://localhost:8001/api/v1',
    );
    return ApiConfig(baseUri: Uri.parse(baseUrl));
  }

  /// Base URI including the version prefix, such as `/api/v1`.
  final Uri baseUri;
  final Duration requestTimeout;
  final Duration reconnectInitialDelay;
  final Duration reconnectMaxDelay;

  /// Resolves an API-relative path without allowing it to discard the version
  /// prefix from [baseUri].
  Uri resolve(String path, {Map<String, Object?> queryParameters = const {}}) {
    final normalizedBasePath = baseUri.path.endsWith('/')
        ? baseUri.path
        : '${baseUri.path}/';
    final normalizedPath = path.startsWith('/') ? path.substring(1) : path;
    final query = <String, String>{
      for (final entry in queryParameters.entries)
        if (entry.value != null) entry.key: entry.value.toString(),
    };

    return baseUri.replace(
      path: '$normalizedBasePath$normalizedPath',
      queryParameters: query.isEmpty ? null : query,
    );
  }

  /// WebSocket endpoint corresponding to the configured REST API origin.
  Uri get eventsUri {
    final uri = resolve('events');
    return uri.replace(scheme: uri.scheme == 'https' ? 'wss' : 'ws');
  }
}
