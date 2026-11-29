/// Curriculum and attempt records, mirroring the formats in README Section 6.2.
library;

class Topic {
  const Topic({
    required this.classId,
    required this.subjectId,
    required this.subjectName,
    required this.term,
    required this.week,
    required this.topicId,
    required this.topicName,
    required this.sustainabilityLink,
  });

  final String classId;
  final String subjectId;
  final String subjectName;
  final int term;
  final int week;
  final String topicId;
  final String topicName;
  final bool sustainabilityLink;

  factory Topic.fromRow(Map<String, String> r) => Topic(
        classId: r['class_id']!,
        subjectId: r['subject_id']!,
        subjectName: r['subject_name']!,
        term: int.parse(r['term']!),
        week: int.parse(r['week']!),
        topicId: r['topic_id']!,
        topicName: r['topic_name']!,
        sustainabilityLink: r['sustainability_link']!.toLowerCase() == 'true',
      );
}

class Objective {
  const Objective({
    required this.objectiveId,
    required this.topicId,
    required this.text,
  });

  final String objectiveId;
  final String topicId;
  final String text;

  factory Objective.fromRow(Map<String, String> r) => Objective(
        objectiveId: r['objective_id']!,
        topicId: r['topic_id']!,
        text: r['objective']!,
      );
}

class Subject {
  const Subject(this.id, this.name);
  final String id;
  final String name;
}

enum ReviewStatus { draft, approved, rejected }

class Question {
  const Question({
    required this.questionId,
    required this.topicId,
    required this.objectiveId,
    required this.source,
    required this.bloomLevel,
    required this.difficultyTag,
    required this.reviewStatus,
    required this.question,
    required this.options,
    required this.answerIndex,
    required this.explanation,
    this.examYear,
    this.generatorModel,
  });

  final String questionId;
  final String topicId;
  final String objectiveId;
  final String source;
  final int? examYear;
  final String bloomLevel;
  final String difficultyTag;
  final ReviewStatus reviewStatus;
  final String? generatorModel;
  final String question;
  final List<String> options;
  final int answerIndex;
  final String explanation;

  bool get isAi => source == 'ai';

  factory Question.fromJson(Map<String, dynamic> j) {
    final options = (j['options'] as List).cast<String>();
    final answer = j['answer'] as String;
    final answerIndex = answer.codeUnitAt(0) - 'A'.codeUnitAt(0);
    if (options.length != 4 || answerIndex < 0 || answerIndex >= 4) {
      throw FormatException('Invalid question ${j['question_id']}');
    }
    return Question(
      questionId: j['question_id'] as String,
      topicId: j['topic_id'] as String,
      objectiveId: j['objective_id'] as String,
      source: j['source'] as String,
      examYear: j['exam_year'] as int?,
      bloomLevel: j['bloom_level'] as String,
      difficultyTag: j['difficulty_tag'] as String,
      reviewStatus: ReviewStatus.values.byName(j['review_status'] as String),
      generatorModel: j['generator_model'] as String?,
      question: j['question'] as String,
      options: options,
      answerIndex: answerIndex,
      explanation: (j['explanation'] as String?) ?? '',
    );
  }
}

enum PracticeMode { weekly, practice, drill, exam }

/// One answered (or skipped) question. Student and school IDs are added
/// only at export time, see [AttemptCsv].
class Attempt {
  const Attempt({
    required this.attemptId,
    required this.topicId,
    required this.questionId,
    required this.sessionId,
    required this.mode,
    required this.isCorrect,
    required this.skipped,
    required this.timeTakenS,
    required this.answeredAt,
    this.appWeek,
  });

  final String attemptId;
  final String topicId;
  final String questionId;
  final String sessionId;
  final PracticeMode mode;
  final bool isCorrect;
  final bool skipped;
  final int timeTakenS;
  final DateTime answeredAt;

  /// The scheme-of-work week the app was set to when this was answered.
  /// Kept on the device for the readiness model; not part of the export.
  final int? appWeek;

  /// [appWeek], or the topic's own week for answers saved before it existed.
  int activityWeek(Topic topic) => appWeek ?? topic.week;

  Map<String, Object?> toDb() => {
        'attempt_id': attemptId,
        'topic_id': topicId,
        'question_id': questionId,
        'session_id': sessionId,
        'mode': mode.name,
        'is_correct': isCorrect ? 1 : 0,
        'skipped': skipped ? 1 : 0,
        'time_taken_s': timeTakenS,
        'answered_at': answeredAt.toUtc().toIso8601String(),
        'app_week': appWeek,
      };

  factory Attempt.fromDb(Map<String, Object?> r) => Attempt(
        attemptId: r['attempt_id'] as String,
        topicId: r['topic_id'] as String,
        questionId: r['question_id'] as String,
        sessionId: r['session_id'] as String,
        mode: PracticeMode.values.byName(r['mode'] as String),
        isCorrect: r['is_correct'] == 1,
        skipped: r['skipped'] == 1,
        timeTakenS: r['time_taken_s'] as int,
        answeredAt: DateTime.parse(r['answered_at'] as String),
        appWeek: r['app_week'] as int?,
      );
}
