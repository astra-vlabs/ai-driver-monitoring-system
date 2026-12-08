import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

class ApiException implements Exception {
  final String message;
  ApiException(this.message);
  @override
  String toString() => message;
}

/// Thin client over the Flask JSON API (`/api/summary`, `/api/days`,
/// `/api/incidents`, `/api/incident/<id>`) plus screenshot URL building.
class ApiClient {
  final String baseUrl;
  final http.Client _client;
  final Duration timeout;

  ApiClient(String baseUrl, {http.Client? client, this.timeout = const Duration(seconds: 8)})
      : baseUrl = baseUrl.trim(),
        _client = client ?? http.Client();

  String get _root => baseUrl.replaceAll(RegExp(r'/+$'), '');

  Uri _uri(String path, [Map<String, String>? query]) {
    final base = Uri.parse('$_root$path');
    return query == null ? base : base.replace(queryParameters: query);
  }

  Future<dynamic> _getJson(Uri uri) async {
    http.Response resp;
    try {
      resp = await _client.get(uri).timeout(timeout);
    } on TimeoutException {
      throw ApiException('Timed out reaching the server.');
    } catch (_) {
      throw ApiException('Cannot reach $_root. Check the server address and network.');
    }
    if (resp.statusCode == 200) {
      return jsonDecode(resp.body);
    }
    if (resp.statusCode == 404) {
      throw ApiException('Not found (404).');
    }
    throw ApiException('Server error (${resp.statusCode}).');
  }

  Future<Summary> summary() async =>
      Summary.fromJson(await _getJson(_uri('/api/summary')) as Map<String, dynamic>);

  Future<List<DaySummary>> days() async {
    final list = await _getJson(_uri('/api/days')) as List;
    return list.map((e) => DaySummary.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<Incident>> incidents({String? day, String? eventType, int limit = 500}) async {
    final query = <String, String>{'limit': '$limit'};
    if (day != null) query['day'] = day;
    if (eventType != null) query['event_type'] = eventType;
    final list = await _getJson(_uri('/api/incidents', query)) as List;
    return list.map((e) => Incident.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Incident> incident(int id) async =>
      Incident.fromJson(await _getJson(_uri('/api/incident/$id')) as Map<String, dynamic>);

  /// Absolute URL for a screenshot given its relative path from the API.
  String screenshotUrl(String relative) => '$_root$relative';

  Future<bool> ping() async {
    try {
      await _getJson(_uri('/healthz'));
      return true;
    } catch (_) {
      return false;
    }
  }

  void close() => _client.close();
}
