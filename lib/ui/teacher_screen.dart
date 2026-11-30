import 'dart:convert';
import 'dart:io';

import 'package:file_selector/file_selector.dart';
import 'package:flutter/material.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../app_state.dart';
import '../data/attempt_csv.dart';
import '../logic/mastery.dart';
import 'theme.dart';
import 'topic_screen.dart';
import 'widgets.dart';

/// "Collect results": a summary of this device's practice and the
/// anonymised attempts.csv export for the Python analysis pipeline.
class TeacherScreen extends StatefulWidget {
  const TeacherScreen({super.key});

  @override
  State<TeacherScreen> createState() => _TeacherScreenState();
}

class _TeacherScreenState extends State<TeacherScreen> {
  final _schoolCtrl = TextEditingController();
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final id = await AppScope.of(context).store.schoolId();
      if (mounted) _schoolCtrl.text = id;
    });
  }

  @override
  void dispose() {
    _schoolCtrl.dispose();
    super.dispose();
  }

  Future<void> _export() async {
    final state = AppScope.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final schoolId = _schoolCtrl.text.trim().isEmpty
          ? await state.store.schoolId()
          : _schoolCtrl.text.trim();
      await state.store.setSchoolId(schoolId);
      final csv = AttemptCsv.build(
        state.attempts,
        studentId: await state.store.studentId(),
        schoolId: schoolId,
      );
      final stamp = DateTime.now().toIso8601String().substring(0, 10);
      final name = 'attempts-$schoolId-$stamp.csv';
      final bytes = utf8.encode(csv);

      if (Platform.isAndroid || Platform.isIOS) {
        final file = File(p.join((await getTemporaryDirectory()).path, name));
        await file.writeAsBytes(bytes);
        await SharePlus.instance.share(ShareParams(
          files: [XFile(file.path, mimeType: 'text/csv')],
          subject: 'StudyBeta attempts export',
        ));
      } else {
        final location = await getSaveLocation(
          suggestedName: name,
          acceptedTypeGroups: const [
            XTypeGroup(label: 'CSV', extensions: ['csv']),
          ],
        );
        if (location == null) return;
        await File(location.path).writeAsBytes(bytes);
        messenger.showSnackBar(SnackBar(content: Text('Saved ${location.path}')));
      }
    } catch (e) {
      messenger.showSnackBar(SnackBar(content: Text('Export failed: $e')));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _clear() async {
    final state = AppScope.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Clear all answers on this device?'),
        content: const Text('Export first if you need these results. This cannot be undone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Clear')),
        ],
      ),
    );
    if (ok == true) await state.clearAttempts();
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final attempts = state.attempts;
    final sessions = attempts.map((a) => a.sessionId).toSet().length;
    final correct = attempts.where((a) => a.isCorrect).length;
    final weak = weakTopics(state.curriculum.topics, state.mastery, state.currentWeek);

    return Scaffold(
      appBar: AppBar(title: const Text('Collect results')),
      body: ContentWidth(
        child: ListView(
          padding: const EdgeInsets.only(bottom: 24),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: Wrap(
                spacing: 24,
                runSpacing: 8,
                children: [
                  _Figure('Answers', '${attempts.length}'),
                  _Figure('Sessions', '$sessions'),
                  _Figure('Accuracy',
                      attempts.isEmpty ? '–' : '${(correct * 100 / attempts.length).round()}%'),
                ],
              ),
            ),
            if (state.readiness != null) ...[
              const SectionHeader('Readiness by subject'),
              for (final s in state.curriculum.subjects)
                if (state.readinessFor(s.id) case final r?)
                  ListTile(
                    dense: true,
                    title: Text(s.name),
                    subtitle: r.reasons.isEmpty ? null : Text('Lowered by: ${r.reasons.first.label}'),
                    trailing: Text(
                      '${(r.pPass * 100).round()}%${r.atRisk ? ' · at risk' : ''}',
                      style: TextStyle(
                        color: r.atRisk ? theme.colorScheme.error : null,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
            ],
            const SectionHeader('Topics to revisit'),
            if (weak.isEmpty)
              const ListTile(title: Text('Every topic taught so far is mastered.'))
            else
              for (final t in weak)
                TopicTile(
                  topic: t,
                  mastery: state.masteryFor(t.topicId),
                  showSubject: true,
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => TopicScreen(topicId: t.topicId)),
                  ),
                ),
            const SectionHeader('Mastery by week'),
            _MasteryGrid(state: state),
            const SectionHeader('Export'),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  TextField(
                    controller: _schoolCtrl,
                    decoration: const InputDecoration(
                      labelText: 'School ID',
                      helperText: 'Use the same random ID on every device in a school.',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'The file contains random IDs only: no names, phone numbers or device identifiers.',
                    style: theme.textTheme.bodySmall,
                  ),
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: _busy || attempts.isEmpty ? null : _export,
                    icon: const Icon(Icons.download),
                    label: const Text('Export attempts.csv'),
                  ),
                  const SizedBox(height: 8),
                  OutlinedButton(
                    onPressed: attempts.isEmpty ? null : _clear,
                    child: const Text('Clear answers on this device'),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Figure extends StatelessWidget {
  const _Figure(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(value, style: theme.textTheme.headlineMedium),
        Text(label, style: theme.textTheme.bodySmall),
      ],
    );
  }
}

/// Subject × week grid coloured by mastery level. Cells share the available
/// width, so all weeks fit on a phone without scrolling sideways.
class _MasteryGrid extends StatelessWidget {
  const _MasteryGrid({required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final weeks = state.curriculum.maxWeek;
    final small = theme.textTheme.labelSmall;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: LayoutBuilder(builder: (context, constraints) {
        final labelWidth = (constraints.maxWidth * 0.3).clamp(96.0, 160.0);
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              SizedBox(width: labelWidth, child: Text('Week', style: small)),
              for (var w = 1; w <= weeks; w++)
                Expanded(child: Center(child: Text('$w', style: small))),
            ]),
            const SizedBox(height: 4),
            for (final s in state.curriculum.subjects)
              Row(children: [
                SizedBox(
                  width: labelWidth,
                  child: Text(s.name, maxLines: 2, overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodySmall),
                ),
                for (var w = 1; w <= weeks; w++)
                  Expanded(child: _cell(scheme, s.id, w)),
              ]),
            const SizedBox(height: 10),
            Wrap(spacing: 14, runSpacing: 6, children: [
              for (final l in MasteryLevel.values)
                Row(mainAxisSize: MainAxisSize.min, children: [
                  Container(
                    width: 12,
                    height: 12,
                    decoration: BoxDecoration(
                      color: _fill(scheme, l),
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                  const SizedBox(width: 4),
                  Text(l.label, style: small),
                ]),
            ]),
          ],
        );
      }),
    );
  }

  static Color _fill(ColorScheme scheme, MasteryLevel l) =>
      l.color(scheme).withValues(alpha: l == MasteryLevel.notStarted ? 0.2 : 0.85);

  Widget _cell(ColorScheme scheme, String subjectId, int week) {
    final topic = state.curriculum
        .topicsForSubject(subjectId)
        .where((t) => t.week == week)
        .firstOrNull;
    if (topic == null) return const SizedBox(height: 30);
    final m = state.masteryFor(topic.topicId);
    return Tooltip(
      message: '${topic.topicName}\n${m.level.label} (${m.answered} answered)',
      child: Container(
        height: 26,
        margin: const EdgeInsets.all(2),
        decoration: BoxDecoration(
          color: _fill(scheme, m.level),
          borderRadius: BorderRadius.circular(4),
        ),
      ),
    );
  }
}
