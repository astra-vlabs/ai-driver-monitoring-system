import 'package:flutter/material.dart';

import '../api.dart';
import '../models.dart';
import '../theme.dart';
import 'event_badge.dart';

/// Photo-first incident card: screenshot with a floating event badge, then a
/// meta row (time, confidence, driver·vehicle). Mirrors the web property-card.
class IncidentCard extends StatelessWidget {
  final Incident incident;
  final ApiClient api;
  final VoidCallback onTap;

  const IncidentCard({
    super.key,
    required this.incident,
    required this.api,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          AspectRatio(
            aspectRatio: 4 / 3,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(AppRadius.md),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  _photo(),
                  Positioned(
                    top: 10,
                    left: 10,
                    child: Material(
                      color: Colors.transparent,
                      elevation: 0,
                      child: EventBadge(
                        label: incident.eventLabel,
                        tone: incident.eventTone,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                incident.clock,
                style: const TextStyle(
                    fontWeight: FontWeight.w600, fontSize: 16, color: AppColors.ink),
              ),
              Text(
                incident.confidencePct,
                style: const TextStyle(color: AppColors.muted, fontSize: 14),
              ),
            ],
          ),
          const SizedBox(height: 2),
          Text(
            '${incident.driverId} · ${incident.vehicleId}',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(color: AppColors.muted, fontSize: 14),
          ),
        ],
      ),
    );
  }

  Widget _photo() {
    if (!incident.hasScreenshot) {
      return Container(
        color: AppColors.surfaceStrong,
        alignment: Alignment.center,
        child: const Text('No screenshot',
            style: TextStyle(color: AppColors.mutedSoft, fontSize: 13)),
      );
    }
    return Image.network(
      api.screenshotUrl(incident.screenshotUrl!),
      fit: BoxFit.cover,
      loadingBuilder: (context, child, progress) =>
          progress == null ? child : const ColoredBox(color: AppColors.surfaceStrong),
      errorBuilder: (context, error, stack) => Container(
        color: AppColors.surfaceStrong,
        alignment: Alignment.center,
        child: const Icon(Icons.image_not_supported_outlined,
            color: AppColors.mutedSoft),
      ),
    );
  }
}
