// Data models mirroring the Flask incident store JSON.

double? _toDoubleOrNull(dynamic v) => v == null ? null : (v as num).toDouble();
int _toInt(dynamic v) => v == null ? 0 : (v as num).toInt();

class Incident {
  final int id;
  final String driverId;
  final String vehicleId;
  final String eventType;
  final String eventLabel;
  final String eventTone;
  final String eventIso;
  final String day;
  final String clock;
  final double confidence;
  final double? gpsLat;
  final double? gpsLng;

  /// Relative screenshot path (e.g. "/screenshots/2026-07-01/..jpg"), or null.
  final String? screenshotUrl;

  Incident({
    required this.id,
    required this.driverId,
    required this.vehicleId,
    required this.eventType,
    required this.eventLabel,
    required this.eventTone,
    required this.eventIso,
    required this.day,
    required this.clock,
    required this.confidence,
    required this.gpsLat,
    required this.gpsLng,
    required this.screenshotUrl,
  });

  factory Incident.fromJson(Map<String, dynamic> j) {
    final type = (j['event_type'] as String?) ?? 'UNKNOWN';
    return Incident(
      id: _toInt(j['id']),
      driverId: (j['driver_id'] as String?) ?? '',
      vehicleId: (j['vehicle_id'] as String?) ?? '',
      eventType: type,
      eventLabel: (j['event_label'] as String?) ?? type,
      eventTone: (j['event_tone'] as String?) ?? 'muted',
      eventIso: (j['event_iso'] as String?) ?? '',
      day: (j['day'] as String?) ?? '',
      clock: (j['clock'] as String?) ?? '',
      confidence: _toDoubleOrNull(j['confidence']) ?? 0,
      gpsLat: _toDoubleOrNull(j['gps_lat']),
      gpsLng: _toDoubleOrNull(j['gps_lng']),
      screenshotUrl: j['screenshot_url'] as String?,
    );
  }

  bool get hasLocation => gpsLat != null && gpsLng != null;
  bool get hasScreenshot => screenshotUrl != null;
  String get confidencePct => '${(confidence * 100).round()}%';
}

class DaySummary {
  final String day;
  final int total;
  final int fatigue;
  final int intoxication;
  final String lastClock;

  DaySummary({
    required this.day,
    required this.total,
    required this.fatigue,
    required this.intoxication,
    required this.lastClock,
  });

  factory DaySummary.fromJson(Map<String, dynamic> j) => DaySummary(
        day: (j['day'] as String?) ?? '',
        total: _toInt(j['total']),
        fatigue: _toInt(j['fatigue']),
        intoxication: _toInt(j['intoxication']),
        lastClock: (j['last_clock'] as String?) ?? '',
      );
}

class Summary {
  final int total;
  final int today;
  final int fatigue;
  final int intoxication;
  final Map<String, int> byType;

  Summary({
    required this.total,
    required this.today,
    required this.fatigue,
    required this.intoxication,
    required this.byType,
  });

  factory Summary.empty() =>
      Summary(total: 0, today: 0, fatigue: 0, intoxication: 0, byType: {});

  factory Summary.fromJson(Map<String, dynamic> j) {
    final raw = (j['by_type'] as Map?) ?? {};
    return Summary(
      total: _toInt(j['total']),
      today: _toInt(j['today']),
      fatigue: _toInt(j['fatigue']),
      intoxication: _toInt(j['intoxication']),
      byType: raw.map((k, v) => MapEntry(k as String, _toInt(v))),
    );
  }
}
