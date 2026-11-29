import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:team389_hackathon/data/attempt_store.dart';
import 'package:team389_hackathon/data/models.dart';

void main() {
  setUpAll(() {
    sqfliteFfiInit();
    databaseFactory = databaseFactoryFfi;
  });

  test('upgrading a version 1 database keeps answers and adds app_week', () async {
    final dir = await Directory.systemTemp.createTemp('studybeta');
    final path = p.join(dir.path, 'v1.db');
    final v1 = await openDatabase(path, version: 1, onCreate: (db, _) async {
      await db.execute('''CREATE TABLE attempts (attempt_id TEXT PRIMARY KEY, topic_id TEXT NOT NULL,
          question_id TEXT NOT NULL, session_id TEXT NOT NULL, mode TEXT NOT NULL,
          is_correct INTEGER NOT NULL, skipped INTEGER NOT NULL, time_taken_s INTEGER NOT NULL,
          answered_at TEXT NOT NULL)''');
      await db.execute('CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)');
      await db.insert('attempts', {
        'attempt_id': 'old', 'topic_id': 'SS2-BIO-T1-W3', 'question_id': 'q', 'session_id': 's',
        'mode': 'weekly', 'is_correct': 1, 'skipped': 0, 'time_taken_s': 9,
        'answered_at': '2026-10-01T10:00:00.000Z',
      });
    });
    await v1.close();

    final store = await AttemptStore.open(path: path);
    await store.addAll([
      Attempt(
        attemptId: 'new', topicId: 'SS2-BIO-T1-W3', questionId: 'q', sessionId: 's2',
        mode: PracticeMode.practice, isCorrect: false, skipped: false, timeTakenS: 5,
        answeredAt: DateTime.utc(2026, 10, 8), appWeek: 4,
      ),
    ]);
    final all = await store.all();
    await store.close();
    await dir.delete(recursive: true);

    expect(all.map((a) => a.attemptId), ['old', 'new']);
    expect(all.first.appWeek, isNull);
    expect(all.last.appWeek, 4);
    const topic = Topic(classId: 'SS2', subjectId: 'BIO', subjectName: 'Biology', term: 1, week: 3,
        topicId: 'SS2-BIO-T1-W3', topicName: 'x', sustainabilityLink: false);
    expect(all.first.activityWeek(topic), 3); // falls back to the topic's week
  });
}
