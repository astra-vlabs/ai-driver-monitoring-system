import 'dart:convert';

import 'package:driver_monitor/api.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

MockClient _mock() {
  return MockClient((request) async {
    final path = request.url.path;
    if (path == '/api/summary') {
      return http.Response(
        jsonEncode({
          'total': 3,
          'today': 1,
          'fatigue': 2,
          'intoxication': 1,
          'by_type': {'FATIGUE_ALERT': 2, 'INTOXICATION_SUSPECTED': 1},
        }),
        200,
      );
    }
    if (path == '/api/days') {
      return http.Response(
        jsonEncode([
          {'day': '2026-07-01', 'total': 3, 'fatigue': 2, 'intoxication': 1, 'last_clock': '22:00:00'}
        ]),
        200,
      );
    }
    if (path == '/api/incidents') {
      return http.Response(
        jsonEncode([
          {
            'id': 1,
            'event_type': 'FATIGUE_ALERT',
            'event_label': 'Fatigue',
            'event_tone': 'warn',
            'driver_id': 'D',
            'vehicle_id': 'V',
            'day': '2026-07-01',
            'clock': '08:00:00',
            'confidence': 0.8,
            'screenshot_url': '/screenshots/a.jpg',
          }
        ]),
        200,
      );
    }
    if (path == '/api/incident/1') {
      return http.Response(
        jsonEncode({'id': 1, 'event_type': 'FATIGUE_ALERT', 'confidence': 0.8}),
        200,
      );
    }
    if (path == '/api/incident/999') {
      return http.Response('not found', 404);
    }
    return http.Response('unexpected ${request.url}', 500);
  });
}

void main() {
  test('summary parses from JSON', () async {
    final api = ApiClient('http://host:8080', client: _mock());
    final s = await api.summary();
    expect(s.total, 3);
    expect(s.fatigue, 2);
  });

  test('days parses list', () async {
    final api = ApiClient('http://host:8080', client: _mock());
    final days = await api.days();
    expect(days, hasLength(1));
    expect(days.first.day, '2026-07-01');
  });

  test('incidents parses and enriches', () async {
    final api = ApiClient('http://host:8080', client: _mock());
    final list = await api.incidents();
    expect(list.first.eventLabel, 'Fatigue');
    expect(list.first.hasScreenshot, isTrue);
  });

  test('single incident', () async {
    final api = ApiClient('http://host:8080', client: _mock());
    final i = await api.incident(1);
    expect(i.id, 1);
  });

  test('404 raises ApiException', () async {
    final api = ApiClient('http://host:8080', client: _mock());
    expect(() => api.incident(999), throwsA(isA<ApiException>()));
  });

  test('screenshotUrl trims trailing slash on base', () {
    final api = ApiClient('http://host:8080/', client: _mock());
    expect(api.screenshotUrl('/screenshots/a.jpg'),
        'http://host:8080/screenshots/a.jpg');
  });
}
