import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:team389_hackathon/data/curriculum_repository.dart';
import 'package:team389_hackathon/data/models.dart';
import 'package:team389_hackathon/logic/readiness.dart';

/// Checks the on-device readiness model against values computed by the
/// Python model (test/fixtures/readiness_parity.json, made by
/// `python -m tests.make_readiness_fixture`).
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late CurriculumRepository curriculum;
  late ReadinessModel model;
  final fixture = jsonDecode(File('test/fixtures/readiness_parity.json').readAsStringSync())
      as Map<String, dynamic>;

  setUpAll(() async {
    curriculum = await CurriculumRepository.load(rootBundle);
    model = await ReadinessModel.load(rootBundle);
  });

  for (final c in (fixture['cases'] as List).cast<Map<String, dynamic>>()) {
    test('matches Python for ${c['student_id']}', () {
      var i = 0;
      final attempts = [
        for (final a in (c['attempts'] as List).cast<Map<String, dynamic>>())
          Attempt(
            attemptId: 'a${i++}',
            topicId: a['topic_id'] as String,
            questionId: 'q',
            sessionId: a['session_id'] as String,
            mode: PracticeMode.values.byName(a['mode'] as String),
            isCorrect: a['is_correct'] as bool,
            skipped: a['skipped'] as bool,
            timeTakenS: 10,
            answeredAt: DateTime.utc(2026, 10, 1),
            appWeek: a['app_week'] as int,
          ),
      ];
      final expected = (c['expected'] as Map).cast<String, Map<String, dynamic>>();
      for (final entry in expected.entries) {
        final x = readinessFeatures(
          subjectId: entry.key,
          topics: curriculum.topics,
          attempts: attempts,
          week: c['week'] as int,
        );
        for (final f in model.features) {
          expect(x[f], closeTo((entry.value[f] as num).toDouble(), 1e-9), reason: '${entry.key} $f');
        }
        expect(model.predict(x).pPass, closeTo((entry.value['p_pass'] as num).toDouble(), 1e-4),
            reason: entry.key);
      }
    });
  }

  test('reasons only list factors that lower the score', () {
    final r = model.predict({
      'weekly_mastery': 0.3,
      'coverage': 0.2,
      'on_time_share': 0.1,
      'streak_share': 0.1,
      'sessions_per_week': 0.2,
      'review_share': 0,
    });
    expect(r.atRisk, isTrue);
    expect(r.reasons, isNotEmpty);
    expect(r.reasons.every((x) => x.effect < -ReadinessModel.minReasonEffect), isTrue);
  });
}
