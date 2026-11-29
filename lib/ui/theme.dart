import 'package:flutter/material.dart';

import '../logic/mastery.dart';

const _seed = Color(0xFF1B6B4A);

ThemeData buildTheme(Brightness brightness) {
  final scheme = ColorScheme.fromSeed(seedColor: _seed, brightness: brightness);
  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    cardTheme: const CardThemeData(margin: EdgeInsets.zero),
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surface,
      surfaceTintColor: Colors.transparent,
    ),
  );
}

extension MasteryStyle on MasteryLevel {
  String get label => switch (this) {
        MasteryLevel.notStarted => 'Not started',
        MasteryLevel.needsWork => 'Needs work',
        MasteryLevel.developing => 'Developing',
        MasteryLevel.mastered => 'Mastered',
      };

  Color color(ColorScheme s) => switch (this) {
        MasteryLevel.notStarted => s.outline,
        MasteryLevel.needsWork => s.error,
        MasteryLevel.developing => const Color(0xFFC98A00),
        MasteryLevel.mastered => const Color(0xFF2E8B57),
      };
}
