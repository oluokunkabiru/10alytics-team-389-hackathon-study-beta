import 'package:flutter/widgets.dart';

import 'data/attempt_store.dart';
import 'data/curriculum_repository.dart';
import 'data/models.dart';
import 'logic/mastery.dart';
import 'logic/readiness.dart';

/// App-wide state: curriculum, stored attempts and the current week.
class AppState extends ChangeNotifier {
  AppState(this.curriculum, this.store, this._attempts, this._currentWeek, this.readiness);

  final CurriculumRepository curriculum;

  /// Null if the bundled model can't be read; the app then hides readiness.
  final ReadinessModel? readiness;
  final AttemptStore store;
  List<Attempt> _attempts;
  int _currentWeek;
  late Map<String, TopicMastery> _mastery = computeMastery(_attempts);

  static Future<AppState> load(AssetBundle bundle, AttemptStore store) async {
    final curriculum = await CurriculumRepository.load(bundle);
    ReadinessModel? readiness;
    try {
      readiness = await ReadinessModel.load(bundle);
    } catch (_) {
      readiness = null;
    }
    return AppState(
      curriculum,
      store,
      await store.all(),
      (await store.currentWeek()).clamp(1, curriculum.maxWeek),
      readiness,
    );
  }

  List<Attempt> get attempts => List.unmodifiable(_attempts);
  int get currentWeek => _currentWeek;
  Map<String, TopicMastery> get mastery => _mastery;
  TopicMastery masteryFor(String topicId) => masteryOf(_mastery, topicId);

  /// Predicted chance of passing [subjectId] at the end of term, as of the
  /// current week. Null until the student has answered something in the
  /// subject, so a fresh install doesn't open with every subject "at risk".
  ReadinessResult? readinessFor(String subjectId) {
    final model = readiness;
    if (model == null) return null;
    final subjectTopics = {
      for (final t in curriculum.topics) if (t.subjectId == subjectId) t.topicId,
    };
    if (!_attempts.any((a) => subjectTopics.contains(a.topicId))) return null;
    return model.predict(readinessFeatures(
      subjectId: subjectId,
      topics: curriculum.topics,
      attempts: _attempts,
      week: _currentWeek,
    ));
  }

  Future<void> setCurrentWeek(int week) async {
    _currentWeek = week;
    notifyListeners();
    await store.setCurrentWeek(week);
  }

  Future<void> recordSession(List<Attempt> session) async {
    await store.addAll(session);
    _attempts = [..._attempts, ...session];
    _mastery = computeMastery(_attempts);
    notifyListeners();
  }

  Future<void> clearAttempts() async {
    await store.clearAttempts();
    _attempts = [];
    _mastery = {};
    notifyListeners();
  }
}

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child})
      : super(notifier: state);

  static AppState of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;
}
