import 'package:flutter/material.dart';

/// Design Tokens màu sắc tập trung (theo chuẩn `lib/app/theme/app_colors.dart` của SourceCodeLeos).
class AppColors {
  const AppColors._();

  // Brand & Primary
  static const brandPrimary = Color(0xFF3D1247);
  static const brandAccent = Color(0xFF5B21B6);
  static const brandTeal = Color(0xFF0F766E);
  static const brandBlue = Color(0xFF2563EB);
  static const brandAmber = Color(0xFFD97706);

  // Canvas & Surface
  static const canvas = Color(0xFFF1F5F9);
  static const surface = Color(0xFFFFFFFF);
  static const surfaceSoft = Color(0xFFF8FAFC);
  static const surfaceHighlight = Color(0xFFEDE9FE);

  // Text
  static const textPrimary = Color(0xFF0F172A);
  static const textSecondary = Color(0xFF475569);
  static const textMuted = Color(0xFF64748B);
  static const textInverse = Color(0xFFFFFFFF);

  // Borders
  static const border = Color(0xFFE2E8F0);
  static const borderAccent = Color(0xFFC4B5FD);

  // Semantics & Waveforms
  static const stateSuccess = Color(0xFF0F766E);
  static const stateWarning = Color(0xFFD97706);
  static const stateDanger = Color(0xFFDC2626);
  static const waveFar = Color(0xFF2563EB);
  static const waveMic = Color(0xFFEF4444);
  static const waveClean = Color(0xFF0D9488);
  static const waveDtd = Color(0xFFF59E0B);
}
