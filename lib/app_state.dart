import 'package:flutter/widgets.dart';

import 'data/attempt_store.dart';
import 'data/curriculum_repository.dart';
import 'data/models.dart';
import 'logic/mastery.dart';

/// App-wide state: curriculum, stored attempts and the current week.
class AppState extends ChangeNotifier {
  AppState(this.curriculum, this.store, this._attempts, this._currentWeek);

  final CurriculumRepository curriculum;
  final AttemptStore store;
  List<Attempt> _attempts;
  int _currentWeek;
  late Map<String, TopicMastery> _mastery = computeMastery(_attempts);

  static Future<AppState> load(AssetBundle bundle, AttemptStore store) async {
    final curriculum = await CurriculumRepository.load(bundle);
    return AppState(
      curriculum,
      store,
      await store.all(),
      (await store.currentWeek()).clamp(1, curriculum.maxWeek),
    );
  }

  List<Attempt> get attempts => List.unmodifiable(_attempts);
  int get currentWeek => _currentWeek;
  Map<String, TopicMastery> get mastery => _mastery;
  TopicMastery masteryFor(String topicId) => masteryOf(_mastery, topicId);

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
