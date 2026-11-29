import 'dart:math';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import 'models.dart';

/// Local SQLite store for answers and a few settings. Works offline.
class AttemptStore {
  AttemptStore._(this._db);

  final Database _db;

  static Future<AttemptStore> open({String? path}) async {
    final dbPath = path ?? p.join(await getDatabasesPath(), 'studybeta.db');
    final db = await openDatabase(
      dbPath,
      version: 2,
      onUpgrade: (db, from, _) async {
        if (from < 2) await db.execute('ALTER TABLE attempts ADD COLUMN app_week INTEGER');
      },
      onCreate: (db, _) async {
        await db.execute('''
          CREATE TABLE attempts (
            attempt_id TEXT PRIMARY KEY,
            topic_id TEXT NOT NULL,
            question_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            skipped INTEGER NOT NULL,
            time_taken_s INTEGER NOT NULL,
            answered_at TEXT NOT NULL,
            app_week INTEGER
          )''');
        await db.execute('CREATE INDEX idx_attempts_topic ON attempts(topic_id)');
        await db.execute(
            'CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)');
      },
    );
    return AttemptStore._(db);
  }

  Future<void> addAll(List<Attempt> attempts) async {
    final batch = _db.batch();
    for (final a in attempts) {
      batch.insert('attempts', a.toDb());
    }
    await batch.commit(noResult: true);
  }

  Future<List<Attempt>> all() async {
    final rows = await _db.query('attempts', orderBy: 'answered_at');
    return rows.map(Attempt.fromDb).toList();
  }

  Future<void> clearAttempts() => _db.delete('attempts');

  Future<String?> getSetting(String key) async {
    final rows = await _db.query('settings', where: 'key = ?', whereArgs: [key]);
    return rows.isEmpty ? null : rows.first['value'] as String;
  }

  Future<void> setSetting(String key, String value) => _db.insert(
        'settings',
        {'key': key, 'value': value},
        conflictAlgorithm: ConflictAlgorithm.replace,
      );

  Future<int> currentWeek() async =>
      int.tryParse(await getSetting('current_week') ?? '') ?? 1;

  Future<void> setCurrentWeek(int week) => setSetting('current_week', '$week');

  /// A random pseudonymous ID for this learner, used only in exports. It is
  /// never a name, phone number or device identifier.
  Future<String> studentId() => _randomIdSetting('student_id', 'STU');

  Future<String> schoolId() => _randomIdSetting('school_id', 'SCH');

  Future<void> setSchoolId(String id) => setSetting('school_id', id);

  Future<String> _randomIdSetting(String key, String prefix) async {
    final existing = await getSetting(key);
    if (existing != null) return existing;
    final id = '$prefix-${randomToken()}';
    await setSetting(key, id);
    return id;
  }

  Future<void> close() => _db.close();
}

String randomToken([int length = 8]) {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  final r = Random.secure();
  return List.generate(length, (_) => chars[r.nextInt(chars.length)]).join();
}
