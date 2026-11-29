import 'package:flutter/material.dart';

import '../app_state.dart';
import '../data/models.dart';
import 'widgets.dart';

class ResultsScreen extends StatelessWidget {
  const ResultsScreen({super.key, required this.topic, required this.attempts});

  final Topic topic;
  final List<Attempt> attempts;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final correct = attempts.where((a) => a.isCorrect).length;
    final skipped = attempts.where((a) => a.skipped).length;
    final seconds = attempts.fold(0, (s, a) => s + a.timeTakenS);
    final byId = state.curriculum.questionsById;
    final missed = attempts.where((a) => !a.isCorrect).toList();

    return Scaffold(
      appBar: AppBar(title: const Text('Results')),
      body: ContentWidth(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(topic.topicName, style: theme.textTheme.titleLarge),
            const SizedBox(height: 16),
            Row(
              children: [
                _Stat(label: 'Score', value: '$correct/${attempts.length}'),
                _Stat(label: 'Skipped', value: '$skipped'),
                _Stat(label: 'Time', value: '${(seconds / 60).toStringAsFixed(1)} min'),
              ],
            ),
            const SizedBox(height: 16),
            Row(children: [
              const Text('Topic mastery: '),
              MasteryChip(state.masteryFor(topic.topicId)),
            ]),
            if (missed.isNotEmpty) ...[
              const SectionHeader('Review these'),
              for (final a in missed)
                if (byId[a.questionId] case final q?)
                  ListTile(
                    title: Text(q.question),
                    subtitle: Text('Answer: ${q.options[q.answerIndex]}'
                        '${q.explanation.isEmpty ? '' : '\n${q.explanation}'}'),
                    isThreeLine: q.explanation.isNotEmpty,
                  ),
            ],
            const SizedBox(height: 24),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Done'),
            ),
          ],
        ),
      ),
    );
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            children: [
              Text(value, style: theme.textTheme.headlineSmall),
              Text(label, style: theme.textTheme.bodySmall),
            ],
          ),
        ),
      ),
    );
  }
}
