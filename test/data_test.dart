import 'package:csv/csv.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:team389_hackathon/data/attempt_csv.dart';
import 'package:team389_hackathon/data/curriculum_repository.dart';
import 'package:team389_hackathon/data/models.dart';
import 'package:team389_hackathon/logic/mastery.dart';

Attempt _attempt(String topic, {bool correct = true, bool skipped = false}) => Attempt(
      attemptId: 'a-${DateTime.now().microsecondsSinceEpoch}',
      topicId: topic,
      questionId: '$topic-Q001',
      sessionId: 's1',
      mode: PracticeMode.weekly,
      isCorrect: correct,
      skipped: skipped,
      timeTakenS: 12,
      answeredAt: DateTime.utc(2026, 11, 29, 10),
    );

Topic _topic(String id, int week) => Topic(
      classId: 'SS2',
      subjectId: 'BIO',
      subjectName: 'Biology',
      term: 1,
      week: week,
      topicId: id,
      topicName: id,
      sustainabilityLink: false,
    );

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('curriculum assets', () {
    late CurriculumRepository repo;
    setUpAll(() async => repo = await CurriculumRepository.load(rootBundle));

    test('loads 3 subjects × 10 weeks', () {
      expect(repo.subjects.map((s) => s.id), unorderedEquals(['AGR', 'BIO', 'GEO']));
      expect(repo.topics, hasLength(30));
      expect(repo.maxWeek, 10);
    });

    test('every topic has objectives and valid questions', () {
      final objectiveIds = repo.objectives.map((o) => o.objectiveId).toSet();
      for (final t in repo.topics) {
        expect(repo.objectivesFor(t.topicId), isNotEmpty, reason: t.topicId);
        final qs = repo.questionsFor(t.topicId);
        expect(qs, isNotEmpty, reason: t.topicId);
        for (final q in qs) {
          expect(q.options.toSet(), hasLength(4), reason: q.questionId);
          expect(objectiveIds, contains(q.objectiveId));
        }
      }
    });
  });

  test('parseCsv handles quoted commas', () {
    final rows = CurriculumRepository.parseCsv('a,b\n1,"x, y"\n');
    expect(rows.single, {'a': '1', 'b': 'x, y'});
  });

  group('mastery', () {
    test('needs a minimum number of answers before a level shows', () {
      final m = computeMastery([_attempt('T1'), _attempt('T1')]);
      expect(m['T1']!.level, MasteryLevel.notStarted);
    });

    test('skips count against mastery', () {
      final m = computeMastery([
        _attempt('T1', correct: false, skipped: true),
        _attempt('T1', correct: false),
        _attempt('T1', correct: false),
        _attempt('T1'),
      ]);
      expect(m['T1']!.accuracy, 0.25);
      expect(m['T1']!.level, MasteryLevel.needsWork);
    });

    test('weakTopics ignores untaught weeks and mastered topics', () {
      final topics = [_topic('W1', 1), _topic('W2', 2), _topic('W3', 3)];
      final m = computeMastery([
        for (var i = 0; i < 6; i++) _attempt('W1'),
        _attempt('W2', correct: false),
        _attempt('W2', correct: false),
        _attempt('W2', correct: false),
      ]);
      expect(weakTopics(topics, m, 2).map((t) => t.topicId), ['W2']);
    });
  });

  test('attempts CSV follows the README schema', () {
    final text = AttemptCsv.build(
      [_attempt('SS2-BIO-T1-W1')],
      studentId: 'STU-ABC',
      schoolId: 'SCH-XYZ',
    );
    final rows = Csv(lineDelimiter: '\n').decode(text.trim());
    expect(rows.first, AttemptCsv.header);
    final row = rows[1].map((c) => c.toString()).toList();
    expect(row.sublist(1, 5), ['STU-ABC', 'SCH-XYZ', 'SS2-BIO-T1-W1', 'SS2-BIO-T1-W1-Q001']);
    expect(row.sublist(6), ['weekly', 'true', 'false', '12', '2026-11-29T10:00:00.000Z']);
  });
}
