/// Build-time settings for the hackathon demo.
class AppConfig {
  static const appName = 'Koadit Learning Insights';
  static const classLabel = 'SS 2';
  static const termLabel = 'First term';

  /// AI-generated questions start as `draft` until a teacher approves them.
  /// The demo shows drafts (marked "Awaiting review") so the banks aren't
  /// empty. Set to false for a pilot build so that only approved questions
  /// reach students.
  static const includeDraftQuestions = true;

  /// Minimum answered questions on a topic before a mastery level is shown.
  static const minAttemptsForMastery = 3;
}
