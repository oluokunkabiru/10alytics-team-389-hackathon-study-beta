import 'dart:convert';

import 'package:csv/csv.dart';
import 'package:flutter/services.dart';

import '../config.dart';
import 'models.dart';

/// Loads the NERDC curriculum map and the weekly topic question banks
/// bundled as assets (curriculum/*.csv, content/question-banks/*.json).
class CurriculumRepository {
  CurriculumRepository._(this.topics, this.objectives, this._questions);

  final List<Topic> topics;
  final List<Objective> objectives;
  final Map<String, List<Question>> _questions;

  static const _bankDir = 'content/question-banks/';

  static Future<CurriculumRepository> load(AssetBundle bundle) async {
    final topics = parseCsv(await bundle.loadString('curriculum/topics.csv'))
        .map(Topic.fromRow)
        .toList()
      ..sort((a, b) {
        final s = a.subjectName.compareTo(b.subjectName);
        return s != 0 ? s : a.week.compareTo(b.week);
      });
    final objectives =
        parseCsv(await bundle.loadString('curriculum/objectives.csv'))
            .map(Objective.fromRow)
            .toList();

    final manifest = await AssetManifest.loadFromAssetBundle(bundle);
    final bankFiles = manifest
        .listAssets()
        .where((a) => a.startsWith(_bankDir) && a.endsWith('.json'));
    final questions = <String, List<Question>>{};
    for (final file in bankFiles) {
      final json = jsonDecode(await bundle.loadString(file)) as Map<String, dynamic>;
      for (final q in (json['questions'] as List).cast<Map<String, dynamic>>()) {
        final question = Question.fromJson(q);
        questions.putIfAbsent(question.topicId, () => []).add(question);
      }
    }
    return CurriculumRepository._(topics, objectives, questions);
  }

  /// Parses a CSV with a header row into maps keyed by column name.
  static List<Map<String, String>> parseCsv(String text) {
    final rows = Csv(lineDelimiter: '\n').decode(text.trim());
    if (rows.isEmpty) return const [];
    final header = rows.first.map((c) => c.toString().trim()).toList();
    return [
      for (final row in rows.skip(1))
        if (row.isNotEmpty && !(row.length == 1 && row.first.toString().isEmpty))
          {
            for (var i = 0; i < header.length; i++)
              header[i]: i < row.length ? row[i].toString() : '',
          },
    ];
  }

  List<Subject> get subjects {
    final seen = <String, Subject>{};
    for (final t in topics) {
      seen.putIfAbsent(t.subjectId, () => Subject(t.subjectId, t.subjectName));
    }
    return seen.values.toList();
  }

  int get maxWeek => topics.fold(0, (m, t) => t.week > m ? t.week : m);

  List<Topic> topicsForSubject(String subjectId) =>
      topics.where((t) => t.subjectId == subjectId).toList();

  List<Topic> topicsForWeek(int week) =>
      topics.where((t) => t.week == week).toList();

  Topic topic(String topicId) => topics.firstWhere((t) => t.topicId == topicId);

  List<Objective> objectivesFor(String topicId) =>
      objectives.where((o) => o.topicId == topicId).toList();

  /// Questions students may see: approved ones, plus drafts in demo builds.
  List<Question> questionsFor(String topicId) => [
        for (final q in _questions[topicId] ?? const <Question>[])
          if (q.reviewStatus == ReviewStatus.approved ||
              (AppConfig.includeDraftQuestions &&
                  q.reviewStatus == ReviewStatus.draft))
            q,
      ];

  Map<String, Question> get questionsById => {
        for (final list in _questions.values)
          for (final q in list) q.questionId: q,
      };
}
