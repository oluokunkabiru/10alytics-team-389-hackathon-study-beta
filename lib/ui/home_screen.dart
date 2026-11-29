import 'package:flutter/material.dart';

import '../app_state.dart';
import '../config.dart';
import '../data/models.dart';
import '../logic/mastery.dart';
import 'subject_screen.dart';
import 'teacher_screen.dart';
import 'topic_screen.dart';
import 'widgets.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final curriculum = state.curriculum;
    final week = state.currentWeek;
    final thisWeek = curriculum.topicsForWeek(week);
    final revisit = weakTopics(curriculum.topics, state.mastery, week - 1, limit: 3);

    return Scaffold(
      appBar: AppBar(
        title: const Text(AppConfig.appName),
        actions: [
          IconButton(
            tooltip: 'Teacher: collect results',
            icon: const Icon(Icons.school_outlined),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => const TeacherScreen()),
            ),
          ),
        ],
      ),
      body: ContentWidth(
        child: ListView(
          padding: const EdgeInsets.only(bottom: 24),
          children: [
            _WeekBar(week: week, maxWeek: curriculum.maxWeek),
            SectionHeader('This week'),
            ...thisWeek.map((t) => TopicTile(
                  topic: t,
                  mastery: state.masteryFor(t.topicId),
                  showSubject: true,
                  onTap: () => _openTopic(context, t),
                )),
            if (revisit.isNotEmpty) ...[
              SectionHeader('Revisit from earlier weeks'),
              ...revisit.map((t) => TopicTile(
                    topic: t,
                    mastery: state.masteryFor(t.topicId),
                    showSubject: true,
                    onTap: () => _openTopic(context, t),
                  )),
            ],
            SectionHeader('Subjects'),
            for (final s in curriculum.subjects)
              _SubjectTile(subject: s, topics: curriculum.topicsForSubject(s.id)),
          ],
        ),
      ),
    );
  }

  void _openTopic(BuildContext context, Topic t) => Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => TopicScreen(topicId: t.topicId)),
      );
}

class _WeekBar extends StatelessWidget {
  const _WeekBar({required this.week, required this.maxWeek});

  final int week;
  final int maxWeek;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
      child: Card(
        color: theme.colorScheme.primaryContainer,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('${AppConfig.classLabel} · ${AppConfig.termLabel}',
                        style: theme.textTheme.labelLarge),
                    Text('Week $week of $maxWeek',
                        style: theme.textTheme.headlineSmall),
                  ],
                ),
              ),
              IconButton.filledTonal(
                tooltip: 'Previous week',
                onPressed: week > 1 ? () => state.setCurrentWeek(week - 1) : null,
                icon: const Icon(Icons.chevron_left),
              ),
              const SizedBox(width: 8),
              IconButton.filledTonal(
                tooltip: 'Next week',
                onPressed:
                    week < maxWeek ? () => state.setCurrentWeek(week + 1) : null,
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SubjectTile extends StatelessWidget {
  const _SubjectTile({required this.subject, required this.topics});

  final Subject subject;
  final List<Topic> topics;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final mastered = topics
        .where((t) => state.masteryFor(t.topicId).level == MasteryLevel.mastered)
        .length;
    final readiness = state.readinessFor(subject.id);
    final scheme = Theme.of(context).colorScheme;
    return ListTile(
      leading: const Icon(Icons.menu_book_outlined),
      title: Text(subject.name),
      subtitle: Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: LinearProgressIndicator(
                    value: topics.isEmpty ? 0 : mastered / topics.length,
                    borderRadius: BorderRadius.circular(4),
                  ),
                ),
                const SizedBox(width: 12),
                Text('$mastered/${topics.length} mastered'),
              ],
            ),
            if (readiness != null)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  'Readiness ${(readiness.pPass * 100).round()}%'
                  '${readiness.atRisk ? ' · at risk' : ''}',
                  style: TextStyle(
                    color: readiness.atRisk ? scheme.error : null,
                    fontWeight: readiness.atRisk ? FontWeight.w600 : null,
                  ),
                ),
              ),
          ],
        ),
      ),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => SubjectScreen(subject: subject)),
      ),
    );
  }
}
