import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:team389_hackathon/app_state.dart';
import 'package:team389_hackathon/data/attempt_store.dart';
import 'package:team389_hackathon/main.dart';
import 'package:team389_hackathon/ui/teacher_screen.dart';

void main() {
  setUpAll(() {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfi;
  });

  testWidgets('home shows this week and the subjects', (tester) async {
    final state = (await tester.runAsync(() async {
      final store = await AttemptStore.open(path: inMemoryDatabasePath);
      return AppState.load(rootBundle, store);
    }))!;

    await tester.pumpWidget(StudyBetaApp(state: state));
    await tester.pumpAndSettle();

    expect(find.text('Week 1 of 10'), findsOneWidget);
    expect(find.text('This week'), findsOneWidget);
    expect(find.text('Nutrient cycling: the carbon cycle'), findsOneWidget);
    expect(find.text('Geography'), findsWidgets);
  });

  testWidgets('teacher mastery grid fits a phone screen', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 3; // 360 x 800 logical, like most Android phones
    addTearDown(tester.view.reset);
    final state = (await tester.runAsync(() async {
      final store = await AttemptStore.open(path: inMemoryDatabasePath);
      return AppState.load(rootBundle, store);
    }))!;

    await tester.pumpWidget(StudyBetaApp(state: state));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Teacher: collect results'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Mastered'), 200,
        scrollable: find.byType(Scrollable).first);

    expect(find.byType(TeacherScreen), findsOneWidget);
    // Every week column and the whole legend are on screen.
    expect(find.text('10'), findsOneWidget);
    final screen = tester.view.physicalSize / tester.view.devicePixelRatio;
    for (final label in ['10', 'Mastered']) {
      expect(tester.getRect(find.text(label)).right, lessThanOrEqualTo(screen.width));
    }
    expect(tester.takeException(), isNull);
  });
}
