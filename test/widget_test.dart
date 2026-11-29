import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:team389_hackathon/app_state.dart';
import 'package:team389_hackathon/data/attempt_store.dart';
import 'package:team389_hackathon/main.dart';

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
}
