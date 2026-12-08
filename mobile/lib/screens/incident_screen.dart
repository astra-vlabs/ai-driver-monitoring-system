import 'package:flutter/material.dart';

import '../api.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/event_badge.dart';

/// Incident detail: full screenshot + fact list. Mirrors the web detail page.
class IncidentScreen extends StatelessWidget {
  final ApiClient api;
  final Incident incident;

  const IncidentScreen({super.key, required this.api, required this.incident});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Incident #${incident.id}')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          EventBadge(
              label: incident.eventLabel, tone: incident.eventTone, large: true),
          const SizedBox(height: 16),
          _screenshot(),
          const SizedBox(height: 24),
          _fact('Event', '${incident.eventLabel}  (${incident.eventType})'),
          _fact('Time (local)', '${incident.day}  ${incident.clock}'),
          _fact('Recorded (UTC)', incident.eventIso),
          _fact('Confidence', incident.confidencePct),
          _fact('Driver', incident.driverId),
          _fact('Vehicle', incident.vehicleId),
          _fact(
            'Location',
            incident.hasLocation
                ? '${incident.gpsLat!.toStringAsFixed(5)}, '
                    '${incident.gpsLng!.toStringAsFixed(5)}'
                : '—',
          ),
        ],
      ),
    );
  }

  Widget _screenshot() {
    if (!incident.hasScreenshot) {
      return Container(
        height: 220,
        decoration: BoxDecoration(
          border: Border.all(color: AppColors.hairline),
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
        alignment: Alignment.center,
        child: const Text('No screenshot was captured for this incident.',
            style: TextStyle(color: AppColors.mutedSoft)),
      );
    }
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: Image.network(
        api.screenshotUrl(incident.screenshotUrl!),
        fit: BoxFit.cover,
        loadingBuilder: (context, child, progress) => progress == null
            ? child
            : const SizedBox(
                height: 220,
                child: Center(
                    child: CircularProgressIndicator(color: AppColors.primary)),
              ),
        errorBuilder: (context, error, stack) => Container(
          height: 220,
          color: AppColors.surfaceStrong,
          alignment: Alignment.center,
          child: const Icon(Icons.image_not_supported_outlined,
              color: AppColors.mutedSoft, size: 36),
        ),
      ),
    );
  }

  Widget _fact(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label.toUpperCase(),
            style: const TextStyle(
              color: AppColors.muted,
              fontSize: 12,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.32,
            ),
          ),
          const SizedBox(height: 4),
          Text(value, style: const TextStyle(fontSize: 16, color: AppColors.ink)),
        ],
      ),
    );
  }
}
