import 'package:flutter/material.dart';

import '../theme.dart';

/// A single metric tile (big number + uppercase label) matching the web cards.
class StatCard extends StatelessWidget {
  final String value;
  final String label;
  final bool accent;

  const StatCard({
    super.key,
    required this.value,
    required this.label,
    this.accent = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.canvas,
        border: Border.all(color: AppColors.hairline),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            value,
            style: TextStyle(
              fontSize: 34,
              height: 1,
              fontWeight: FontWeight.w700,
              letterSpacing: -1,
              color: accent ? AppColors.primary : AppColors.ink,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            label.toUpperCase(),
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.32,
              color: AppColors.muted,
            ),
          ),
        ],
      ),
    );
  }
}
