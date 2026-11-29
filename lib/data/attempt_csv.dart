import 'package:csv/csv.dart';

import 'models.dart';

/// Builds the anonymised `attempts.csv` described in README Section 6.2.
class AttemptCsv {
  static const header = [
    'attempt_id',
    'student_id',
    'school_id',
    'topic_id',
    'question_id',
    'session_id',
    'mode',
    'is_correct',
    'skipped',
    'time_taken_s',
    'answered_at',
  ];

  static String build(
    List<Attempt> attempts, {
    required String studentId,
    required String schoolId,
  }) {
    final rows = <List<Object>>[
      header,
      for (final a in attempts)
        [
          a.attemptId,
          studentId,
          schoolId,
          a.topicId,
          a.questionId,
          a.sessionId,
          a.mode.name,
          a.isCorrect,
          a.skipped,
          a.timeTakenS,
          a.answeredAt.toUtc().toIso8601String(),
        ],
    ];
    return '${Csv(lineDelimiter: '\n').encode(rows)}\n';
  }
}
