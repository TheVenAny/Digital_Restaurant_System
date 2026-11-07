import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'api_config.dart';

typedef AccessTokenProvider = Future<String?> Function();
typedef JsonDecoder<T> = T Function(Object? json);

final class ApiResponse<T> {
  const ApiResponse({
    required this.statusCode,
    required this.headers,
    required this.data,
  });

  final int statusCode;
  final Map<String, String> headers;
  final T data;
}

sealed class ApiClientException implements Exception {
  const ApiClientException(this.message);

  final String message;

  @override
  String toString() => '$runtimeType: $message';
}

final class ApiTransportException extends ApiClientException {
  const ApiTransportException(super.message, {this.cause});

  final Object? cause;
}

final class ApiProtocolException extends ApiClientException {
  const ApiProtocolException(super.message, {this.cause});

  final Object? cause;
}

final class ApiHttpException extends ApiClientException {
  const ApiHttpException({
    required this.statusCode,
    required String message,
    this.details,
  }) : super(message);

  final int statusCode;
  final Object? details;
}

/// Typed JSON client for the versioned REST API.
final class RestClient {
  RestClient({
    required ApiConfig config,
    http.Client? httpClient,
    AccessTokenProvider? accessTokenProvider,
  }) : _config = config,
       _httpClient = httpClient ?? http.Client(),
       _ownsHttpClient = httpClient == null,
       _accessTokenProvider = accessTokenProvider;

  final ApiConfig _config;
  final http.Client _httpClient;
  final bool _ownsHttpClient;
  final AccessTokenProvider? _accessTokenProvider;

  Future<ApiResponse<T>> get<T>(
    String path, {
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) {
    return send(
      method: 'GET',
      path: path,
      queryParameters: queryParameters,
      headers: headers,
      decode: decode,
    );
  }

  Future<ApiResponse<T>> post<T>(
    String path, {
    Object? body,
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) {
    return send(
      method: 'POST',
      path: path,
      body: body,
      queryParameters: queryParameters,
      headers: headers,
      decode: decode,
    );
  }

  Future<ApiResponse<T>> put<T>(
    String path, {
    Object? body,
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) {
    return send(
      method: 'PUT',
      path: path,
      body: body,
      queryParameters: queryParameters,
      headers: headers,
      decode: decode,
    );
  }

  Future<ApiResponse<T>> patch<T>(
    String path, {
    Object? body,
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) {
    return send(
      method: 'PATCH',
      path: path,
      body: body,
      queryParameters: queryParameters,
      headers: headers,
      decode: decode,
    );
  }

  Future<ApiResponse<T>> delete<T>(
    String path, {
    Object? body,
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) {
    return send(
      method: 'DELETE',
      path: path,
      body: body,
      queryParameters: queryParameters,
      headers: headers,
      decode: decode,
    );
  }

  Future<ApiResponse<T>> send<T>({
    required String method,
    required String path,
    Object? body,
    Map<String, Object?> queryParameters = const {},
    Map<String, String> headers = const {},
    required JsonDecoder<T> decode,
  }) async {
    final request = http.Request(
      method,
      _config.resolve(path, queryParameters: queryParameters),
    );
    request.headers.addAll({'Accept': 'application/json', ...headers});

    final token = await _accessTokenProvider?.call();
    if (token != null && token.isNotEmpty) {
      request.headers.putIfAbsent('Authorization', () => 'Bearer ' + token);
    }
    if (body != null) {
      request.headers.putIfAbsent('Content-Type', () => 'application/json');
      request.body = jsonEncode(body);
    }

    late final http.Response response;
    try {
      final streamed = await _httpClient
          .send(request)
          .timeout(_config.requestTimeout);
      response = await http.Response.fromStream(
        streamed,
      ).timeout(_config.requestTimeout);
    } on TimeoutException catch (error) {
      throw ApiTransportException('API request timed out', cause: error);
    } on http.ClientException catch (error) {
      throw ApiTransportException('API request failed', cause: error);
    }

    final payload = _decodePayload(response);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ApiHttpException(
        statusCode: response.statusCode,
        message: _errorMessage(payload, response.statusCode),
        details: payload,
      );
    }

    try {
      return ApiResponse(
        statusCode: response.statusCode,
        headers: Map.unmodifiable(response.headers),
        data: decode(payload),
      );
    } on ApiClientException {
      rethrow;
    } on Object catch (error) {
      throw ApiProtocolException(
        'API response did not match the expected shape',
        cause: error,
      );
    }
  }

  Object? _decodePayload(http.Response response) {
    if (response.bodyBytes.isEmpty) {
      return null;
    }
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on Object catch (error) {
      throw ApiProtocolException(
        'API response was not valid JSON',
        cause: error,
      );
    }
  }

  String _errorMessage(Object? payload, int statusCode) {
    if (payload is Map) {
      final message =
          payload['message'] ?? payload['detail'] ?? payload['error'];
      if (message is String && message.isNotEmpty) {
        return message;
      }
    }
    return 'API request failed with status $statusCode';
  }

  void close() {
    if (_ownsHttpClient) {
      _httpClient.close();
    }
  }
}
