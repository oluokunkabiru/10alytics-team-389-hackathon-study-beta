import 'package:flutter/material.dart';

import '../app_state.dart';
import '../data/models.dart';
import 'topic_screen.dart';
import 'widgets.dart';

class SubjectScreen extends StatelessWidget {
  const SubjectScreen({super.key, required this.subject});

  final Subject subject;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final topics = state.curriculum.topicsForSubject(subject.id);
    final readiness = state.readinessFor(subject.id);
    return Scaffold(
      appBar: AppBar(title: Text(subject.name)),
      body: ContentWidth(
        child: ListView(
          children: [
            if (readiness != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
                child: ReadinessCard(result: readiness, week: state.currentWeek),
              ),
            for (final t in topics)
              Container(
                color: t.week == state.currentWeek
                    ? Theme.of(context).colorScheme.secondaryContainer.withValues(alpha: 0.5)
                    : null,
                child: TopicTile(
                  topic: t,
                  mastery: state.masteryFor(t.topicId),
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => TopicScreen(topicId: t.topicId)),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
