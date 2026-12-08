import 'package:flutter/material.dart';

/// Design tokens transcribed from DESIGN.md (Airbnb design system):
/// white canvas, a single Rausch accent, soft rounded corners, one shadow tier.
class AppColors {
  static const primary = Color(0xFFFF385C); // Rausch
  static const primaryActive = Color(0xFFE00B41);
  static const ink = Color(0xFF222222);
  static const body = Color(0xFF3F3F3F);
  static const muted = Color(0xFF6A6A6A);
  static const mutedSoft = Color(0xFF929292);
  static const hairline = Color(0xFFDDDDDD);
  static const hairlineSoft = Color(0xFFEBEBEB);
  static const canvas = Color(0xFFFFFFFF);
  static const surfaceSoft = Color(0xFFF7F7F7);
  static const surfaceStrong = Color(0xFFF2F2F2);
  static const danger = Color(0xFFC13515);
  static const warn = Color(0xFFB35900);
}

class AppRadius {
  static const double sm = 8;
  static const double md = 14;
  static const double lg = 20;
  static const double full = 9999;
}

/// The system's single shadow tier (card hover float in DESIGN.md).
const List<BoxShadow> kCardShadow = [
  BoxShadow(color: Color(0x05000000), blurRadius: 0, spreadRadius: 1),
  BoxShadow(color: Color(0x0A000000), blurRadius: 6, offset: Offset(0, 2)),
  BoxShadow(color: Color(0x1A000000), blurRadius: 8, offset: Offset(0, 4)),
];

/// Foreground/background/border colours for an event-type "tone".
class EventTone {
  final Color fg;
  final Color bg;
  final Color border;
  const EventTone(this.fg, this.bg, this.border);
}

EventTone toneFor(String tone) {
  switch (tone) {
    case 'danger':
      return const EventTone(
          AppColors.danger, Color(0xFFFDECEA), Color(0xFFF6C7C0));
    case 'warn':
      return const EventTone(
          AppColors.warn, Color(0xFFFBF1E6), Color(0xFFF0DCC2));
    case 'soft':
      return const EventTone(
          AppColors.primaryActive, Color(0xFFFFF0F3), Color(0xFFFFD1DA));
    default:
      return const EventTone(
          AppColors.muted, AppColors.surfaceStrong, AppColors.hairline);
  }
}

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(
    seedColor: AppColors.primary,
    brightness: Brightness.light,
  ).copyWith(
    primary: AppColors.primary,
    surface: AppColors.canvas,
  );

  final base = ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: AppColors.canvas,
    // DESIGN.md substitutes Inter for Airbnb Cereal; falls back to the system
    // font if Inter is unavailable on the device.
    fontFamily: 'Inter',
  );

  return base.copyWith(
    textTheme: base.textTheme.apply(
      bodyColor: AppColors.ink,
      displayColor: AppColors.ink,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.canvas,
      foregroundColor: AppColors.ink,
      surfaceTintColor: AppColors.canvas,
      elevation: 0,
      scrolledUnderElevation: 0.5,
      centerTitle: false,
    ),
  );
}
