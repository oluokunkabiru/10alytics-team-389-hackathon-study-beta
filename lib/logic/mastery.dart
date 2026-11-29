import '../config.dart';
import '../data/models.dart';

enum MasteryLevel { notStarted, needsWork, developing, mastered }

class TopicMastery {
  const TopicMastery({
    required this.topicId,
    required this.answered,
    required this.correct,
  });

  final String topicId;

  /// Questions shown, including skipped ones (a skip counts as not correct).
  final int answered;
  final int correct;

  /// Smoothed estimate of P(correct): (correct + 1) / (answered + 2).
  /// It starts at 0.5 with no data and avoids extreme values from one or
  /// two answers. This rule-based estimate will be replaced by the
  /// weak-topic model's exported weights (README Section 7.2).
  double get score => (correct + 1) / (answered + 2);

  /// Raw accuracy for display, or null when there are no answers yet.
  double? get accuracy => answered == 0 ? null : correct / answered;

  MasteryLevel get level {
    if (answered < AppConfig.minAttemptsForMastery) return MasteryLevel.notStarted;
    if (score >= 0.75) return MasteryLevel.mastered;
    if (score >= 0.5) return MasteryLevel.developing;
    return MasteryLevel.needsWork;
  }
}

Map<String, TopicMastery> computeMastery(Iterable<Attempt> attempts) {
  final answered = <String, int>{};
  final correct = <String, int>{};
  for (final a in attempts) {
    answered.update(a.topicId, (v) => v + 1, ifAbsent: () => 1);
    if (a.isCorrect && !a.skipped) {
      correct.update(a.topicId, (v) => v + 1, ifAbsent: () => 1);
    }
  }
  return {
    for (final id in answered.keys)
      id: TopicMastery(topicId: id, answered: answered[id]!, correct: correct[id] ?? 0),
  };
}

TopicMastery masteryOf(Map<String, TopicMastery> m, String topicId) =>
    m[topicId] ?? TopicMastery(topicId: topicId, answered: 0, correct: 0);

/// Topics already taught (week <= [currentWeek]) ranked weakest first, so
/// practice goes to the right topics first. Topics not yet practised rank
/// next to weak ones, and earlier weeks come before later ones on ties.
List<Topic> weakTopics(
  List<Topic> topics,
  Map<String, TopicMastery> mastery,
  int currentWeek, {
  int limit = 5,
}) {
  final taught = topics.where((t) => t.week <= currentWeek).toList();
  taught.sort((a, b) {
    final c = masteryOf(mastery, a.topicId)
        .score
        .compareTo(masteryOf(mastery, b.topicId).score);
    return c != 0 ? c : a.week.compareTo(b.week);
  });
  return taught
      .where((t) => masteryOf(mastery, t.topicId).level != MasteryLevel.mastered)
      .take(limit)
      .toList();
}
