import 'package:flutter/material.dart';

import '../data/models.dart';
import '../logic/mastery.dart';
import '../logic/readiness.dart';
import 'theme.dart';

class MasteryChip extends StatelessWidget {
  const MasteryChip(this.mastery, {super.key});

  final TopicMastery mastery;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final level = mastery.level;
    final color = level.color(scheme);
    final acc = mastery.accuracy;
    final text = level == MasteryLevel.notStarted || acc == null
        ? level.label
        : '${level.label} · ${(acc * 100).round()}%';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(
        text,
        style: Theme.of(context)
            .textTheme
            .labelSmall
            ?.copyWith(color: color, fontWeight: FontWeight.w600),
      ),
    );
  }
}

class SustainabilityBadge extends StatelessWidget {
  const SustainabilityBadge({super.key});

  @override
  Widget build(BuildContext context) {
    return const Tooltip(
      message: 'Carries sustainability content',
      child: Icon(Icons.eco, size: 18, color: Color(0xFF2E8B57)),
    );
  }
}

class TopicTile extends StatelessWidget {
  const TopicTile({
    super.key,
    required this.topic,
    required this.mastery,
    required this.onTap,
    this.showSubject = false,
  });

  final Topic topic;
  final TopicMastery mastery;
  final VoidCallback onTap;
  final bool showSubject;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListTile(
      onTap: onTap,
      leading: CircleAvatar(
        backgroundColor: theme.colorScheme.primaryContainer,
        foregroundColor: theme.colorScheme.onPrimaryContainer,
        child: Text('${topic.week}'),
      ),
      title: Row(
        children: [
          Flexible(child: Text(topic.topicName)),
          if (topic.sustainabilityLink) ...[
            const SizedBox(width: 6),
            const SustainabilityBadge(),
          ],
        ],
      ),
      subtitle: Padding(
        padding: const EdgeInsets.only(top: 4),
        // Wraps onto a second line on narrow screens or with large text.
        child: Wrap(
          spacing: 8,
          runSpacing: 4,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(showSubject ? topic.subjectName : 'Week ${topic.week}'),
            MasteryChip(mastery),
          ],
        ),
      ),
      trailing: const Icon(Icons.chevron_right),
    );
  }
}

class SectionHeader extends StatelessWidget {
  const SectionHeader(this.text, {super.key, this.trailing});

  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 8),
      child: Row(
        children: [
          Expanded(
            child: Text(text, style: Theme.of(context).textTheme.titleMedium),
          ),
          ?trailing,
        ],
      ),
    );
  }
}

/// Centres content and caps its width so desktop windows stay readable.
class ContentWidth extends StatelessWidget {
  const ContentWidth({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 760),
          child: child,
        ),
      );
}

/// Predicted chance of passing a subject, with what is lowering it.
class ReadinessCard extends StatelessWidget {
  const ReadinessCard({super.key, required this.result, required this.week});

  final ReadinessResult result;
  final int week;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final color = result.atRisk ? scheme.error : MasteryLevel.mastered.color(scheme);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('End-of-term readiness', style: theme.textTheme.labelLarge),
            const SizedBox(height: 4),
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text('${(result.pPass * 100).round()}%', style: theme.textTheme.headlineMedium),
                const SizedBox(width: 8),
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text('predicted chance of passing', style: theme.textTheme.bodySmall),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Row(children: [
              Icon(result.atRisk ? Icons.warning_amber_rounded : Icons.check_circle_outline,
                  size: 18, color: color),
              const SizedBox(width: 6),
              Text(result.atRisk ? 'At risk' : 'On track',
                  style: theme.textTheme.labelLarge?.copyWith(color: color)),
              const SizedBox(width: 8),
              Text('as of week $week', style: theme.textTheme.bodySmall),
            ]),
            if (result.reasons.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text('What is lowering it', style: theme.textTheme.labelMedium),
              for (final r in result.reasons.take(3))
                Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: Row(children: [
                    const Icon(Icons.arrow_downward, size: 14),
                    const SizedBox(width: 6),
                    Expanded(child: Text(_sentence(r.label))),
                  ]),
                ),
            ],
          ],
        ),
      ),
    );
  }

  static String _sentence(String label) => '${label[0].toUpperCase()}${label.substring(1)}';
}
