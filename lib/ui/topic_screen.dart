import 'package:flutter/material.dart';

import '../app_state.dart';
import '../data/models.dart';
import 'quiz_screen.dart';
import 'widgets.dart';

class TopicScreen extends StatelessWidget {
  const TopicScreen({super.key, required this.topicId});

  final String topicId;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final curriculum = state.curriculum;
    final topic = curriculum.topic(topicId);
    final objectives = curriculum.objectivesFor(topicId);
    final questions = curriculum.questionsFor(topicId);
    final mastery = state.masteryFor(topicId);
    final theme = Theme.of(context);
    final mode = topic.week == state.currentWeek
        ? PracticeMode.weekly
        : PracticeMode.practice;

    return Scaffold(
      appBar: AppBar(title: Text(topic.subjectName)),
      body: ContentWidth(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text('Week ${topic.week}', style: theme.textTheme.labelLarge),
            const SizedBox(height: 4),
            Text(topic.topicName, style: theme.textTheme.headlineSmall),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                MasteryChip(mastery),
                Text('${mastery.answered} answered', style: theme.textTheme.bodySmall),
                if (topic.sustainabilityLink)
                  const Row(mainAxisSize: MainAxisSize.min, children: [
                    SustainabilityBadge(),
                    SizedBox(width: 4),
                    Text('Sustainability topic'),
                  ]),
              ],
            ),
            const SectionHeader('Learning objectives'),
            for (final o in objectives)
              ListTile(
                dense: true,
                leading: const Icon(Icons.check_circle_outline),
                title: Text(o.text),
              ),
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: questions.isEmpty
                  ? null
                  : () => Navigator.of(context).push(MaterialPageRoute(
                        builder: (_) => QuizScreen(topic: topic, mode: mode),
                      )),
              icon: const Icon(Icons.play_arrow),
              label: Text(questions.isEmpty
                  ? 'No questions yet'
                  : mode == PracticeMode.weekly
                      ? "Start this week's practice (${questions.length} questions)"
                      : 'Practise this topic (${questions.length} questions)'),
            ),
          ],
        ),
      ),
    );
  }
}
