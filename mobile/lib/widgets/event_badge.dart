import 'package:flutter/material.dart';

import '../theme.dart';

/// A pill badge coloured by the event tone — mirrors the web dashboard badge.
class EventBadge extends StatelessWidget {
  final String label;
  final String tone;
  final bool large;

  const EventBadge({
    super.key,
    required this.label,
    required this.tone,
    this.large = false,
  });

  @override
  Widget build(BuildContext context) {
    final t = toneFor(tone);
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: large ? 14 : 12,
        vertical: large ? 6 : 4,
      ),
      decoration: BoxDecoration(
        color: t.bg,
        borderRadius: BorderRadius.circular(AppRadius.full),
        border: Border.all(color: t.border),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: t.fg,
          fontWeight: FontWeight.w600,
          fontSize: large ? 14 : 13,
        ),
      ),
    );
  }
}
