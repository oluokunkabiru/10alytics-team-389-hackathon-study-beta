import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart';

import '../data/models.dart';

/// One factor that lowered a readiness score, from the model's SHAP values.
class ReadinessReason {
  const ReadinessReason(this.label, this.effect);
  final String label;

  /// Change in log-odds of passing; always negative here.
  final double effect;
}

class ReadinessResult {
  const ReadinessResult({
    required this.pPass,
    required this.atRisk,
    required this.reasons,
    required this.features,
  });

  final double pPass;
  final bool atRisk;
  final List<ReadinessReason> reasons;
  final Map<String, double> features;
}

/// The readiness model (README Section 7.3), evaluated on the device from
/// the weights exported by `python -m src.models.train` to
/// `models/readiness.json`. No internet needed.
class ReadinessModel {
  ReadinessModel({
    required this.features,
    required this.labels,
    required this.mean,
    required this.scale,
    required this.coef,
    required this.intercept,
    required this.threshold,
  });

  /// Same cut-off as MIN_REASON_EFFECT in src/models/readiness.py.
  static const minReasonEffect = 0.1;

  final List<String> features;
  final Map<String, String> labels;
  final List<double> mean;
  final List<double> scale;
  final List<double> coef;
  final double intercept;
  final double threshold;

  factory ReadinessModel.fromJson(Map<String, dynamic> j) {
    List<double> nums(String k) => (j[k] as List).map((v) => (v as num).toDouble()).toList();
    final model = ReadinessModel(
      features: (j['features'] as List).cast<String>(),
      labels: (j['labels'] as Map).cast<String, String>(),
      mean: nums('mean'),
      scale: nums('scale'),
      coef: nums('coef'),
      intercept: (j['intercept'] as num).toDouble(),
      threshold: (j['threshold'] as num).toDouble(),
    );
    final missing = model.features.where((f) => !readinessFeatureNames.contains(f));
    if (missing.isNotEmpty) {
      throw FormatException('readiness.json uses unknown features: ${missing.join(', ')}');
    }
    return model;
  }

  static Future<ReadinessModel> load(AssetBundle bundle) async =>
      ReadinessModel.fromJson(jsonDecode(await bundle.loadString('models/readiness.json')));

  ReadinessResult predict(Map<String, double> x) {
    var logit = intercept;
    final reasons = <ReadinessReason>[];
    for (var i = 0; i < features.length; i++) {
      final contribution = coef[i] * (x[features[i]]! - mean[i]) / scale[i];
      logit += contribution;
      if (contribution < -minReasonEffect) {
        reasons.add(ReadinessReason(labels[features[i]] ?? features[i], contribution));
      }
    }
    reasons.sort((a, b) => a.effect.compareTo(b.effect));
    final p = 1 / (1 + exp(-logit));
    return ReadinessResult(pPass: p, atRisk: p < threshold, reasons: reasons, features: x);
  }
}

const readinessFeatureNames = {
  'weekly_mastery',
  'coverage',
  'on_time_share',
  'streak_share',
  'sessions_per_week',
  'review_share',
};

/// Readiness features for one subject as of [week], matching
/// `snapshot()` in src/models/readiness.py:
///
/// * weekly_mastery: mean smoothed mastery over taught topics, counting
///   taught topics never practised at 0.5;
/// * coverage: share of taught topics practised;
/// * on_time_share: share of taught topics practised in the week taught;
/// * streak_share: longest run of consecutive active weeks ÷ week;
/// * sessions_per_week: practice sessions ÷ week;
/// * review_share: share of answers given in revision (practice) mode.
///
/// An answer's week is [Attempt.appWeek], the scheme-of-work week the app was
/// set to when it was given (the Python side derives it from the date).
Map<String, double> readinessFeatures({
  required String subjectId,
  required List<Topic> topics,
  required List<Attempt> attempts,
  required int week,
}) {
  final subjectTopics = {for (final t in topics) if (t.subjectId == subjectId) t.topicId: t};
  final taught = subjectTopics.values.where((t) => t.week <= week).toList();
  final mine = attempts
      .where((a) => subjectTopics.containsKey(a.topicId) && a.activityWeek(subjectTopics[a.topicId]!) <= week)
      .toList();

  if (mine.isEmpty || taught.isEmpty) {
    return {
      'weekly_mastery': 0.5,
      'coverage': 0,
      'on_time_share': 0,
      'streak_share': 0,
      'sessions_per_week': 0,
      'review_share': 0,
    };
  }

  final answered = <String, int>{};
  final correct = <String, int>{};
  final onTime = <String>{};
  final activeWeeks = <int>{};
  final sessions = <String>{};
  var review = 0;
  for (final a in mine) {
    final topic = subjectTopics[a.topicId]!;
    final w = a.activityWeek(topic);
    answered.update(a.topicId, (v) => v + 1, ifAbsent: () => 1);
    if (a.isCorrect && !a.skipped) correct.update(a.topicId, (v) => v + 1, ifAbsent: () => 1);
    if (w == topic.week) onTime.add(a.topicId);
    activeWeeks.add(w);
    sessions.add(a.sessionId);
    if (a.mode == PracticeMode.practice) review++;
  }

  var masterySum = 0.0;
  var practised = 0;
  var onTimeCount = 0;
  for (final t in taught) {
    final n = answered[t.topicId] ?? 0;
    if (n > 0) {
      practised++;
      masterySum += ((correct[t.topicId] ?? 0) + 1) / (n + 2);
    }
    if (onTime.contains(t.topicId)) onTimeCount++;
  }
  final meanMastery = practised == 0 ? 0.5 : masterySum / practised;
  final unpractised = taught.length - practised;

  final sortedWeeks = activeWeeks.toList()..sort();
  var longest = 0, run = 0;
  for (var i = 0; i < sortedWeeks.length; i++) {
    run = (i > 0 && sortedWeeks[i] == sortedWeeks[i - 1] + 1) ? run + 1 : 1;
    longest = max(longest, run);
  }

  return {
    'weekly_mastery': (meanMastery * practised + 0.5 * unpractised) / taught.length,
    'coverage': practised / taught.length,
    'on_time_share': onTimeCount / taught.length,
    'streak_share': longest / week,
    'sessions_per_week': sessions.length / week,
    'review_share': review / mine.length,
  };
}
