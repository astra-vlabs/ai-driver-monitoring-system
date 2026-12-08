import 'package:flutter_test/flutter_test.dart';
import 'package:driver_monitor/models.dart';

void main() {
  group('Incident.fromJson', () {
    final json = {
      'id': 7,
      'driver_id': 'DRV-0042',
      'vehicle_id': 'ZW-4521-H',
      'event_type': 'FATIGUE_ALERT',
      'event_label': 'Fatigue',
      'event_tone': 'warn',
      'event_iso': '2026-07-01T08:00:00Z',
      'day': '2026-07-01',
      'clock': '08:00:00',
      'confidence': 0.82,
      'gps_lat': -17.8292,
      'gps_lng': 31.0522,
      'screenshot_url': '/screenshots/2026-07-01/x.jpg',
    };

    test('parses all fields', () {
      final i = Incident.fromJson(json);
      expect(i.id, 7);
      expect(i.driverId, 'DRV-0042');
      expect(i.eventLabel, 'Fatigue');
      expect(i.eventTone, 'warn');
      expect(i.confidence, 0.82);
      expect(i.confidencePct, '82%');
      expect(i.hasLocation, isTrue);
      expect(i.hasScreenshot, isTrue);
    });

    test('handles missing screenshot and gps', () {
      final i = Incident.fromJson({
        ...json,
        'screenshot_url': null,
        'gps_lat': null,
        'gps_lng': null,
      });
      expect(i.hasScreenshot, isFalse);
      expect(i.hasLocation, isFalse);
    });

    test('falls back to event_type when label absent', () {
      final i = Incident.fromJson({
        'id': 1,
        'event_type': 'INTOXICATION_SUSPECTED',
        'confidence': 0.5,
      });
      expect(i.eventLabel, 'INTOXICATION_SUSPECTED');
      expect(i.eventTone, 'muted');
    });
  });

  test('Summary.fromJson and empty', () {
    final s = Summary.fromJson({
      'total': 5,
      'today': 2,
      'fatigue': 3,
      'intoxication': 1,
      'by_type': {'FATIGUE_ALERT': 3, 'INTOXICATION_SUSPECTED': 1},
    });
    expect(s.total, 5);
    expect(s.byType['FATIGUE_ALERT'], 3);

    final empty = Summary.empty();
    expect(empty.total, 0);
    expect(empty.byType, isEmpty);
  });

  test('DaySummary.fromJson', () {
    final d = DaySummary.fromJson({
      'day': '2026-07-01',
      'total': 4,
      'fatigue': 3,
      'intoxication': 1,
      'last_clock': '22:05:00',
    });
    expect(d.day, '2026-07-01');
    expect(d.total, 4);
    expect(d.intoxication, 1);
    expect(d.lastClock, '22:05:00');
  });
}
