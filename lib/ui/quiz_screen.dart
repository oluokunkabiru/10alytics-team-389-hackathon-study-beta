import 'dart:math';

import 'package:flutter/material.dart';
import 'package:uuid/uuid.dart';

import '../app_state.dart';
import '../data/models.dart';
import 'results_screen.dart';
import 'widgets.dart';

class QuizScreen extends StatefulWidget {
  const QuizScreen({super.key, required this.topic, required this.mode});

  final Topic topic;
  final PracticeMode mode;

  @override
  State<QuizScreen> createState() => _QuizScreenState();
}

class _QuizScreenState extends State<QuizScreen> {
  static const _uuid = Uuid();

  late final List<Question> _questions;
  final _sessionId = _uuid.v4();
  final _attempts = <Attempt>[];
  final _watch = Stopwatch();
  int _index = 0;
  int? _selected;
  bool _saved = false;
  bool _initialised = false;
  late final int _appWeek;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_initialised) return;
    _initialised = true;
    _appWeek = AppScope.of(context).currentWeek;
    _questions = [...AppScope.of(context).curriculum.questionsFor(widget.topic.topicId)]
      ..shuffle(Random());
    _watch.start();
  }

  Question get _q => _questions[_index];
  bool get _answered => _selected != null || _attempts.length > _index;

  void _record({required bool skipped, int? choice}) {
    _watch.stop();
    _attempts.add(Attempt(
      attemptId: _uuid.v4(),
      topicId: _q.topicId,
      questionId: _q.questionId,
      sessionId: _sessionId,
      mode: widget.mode,
      isCorrect: !skipped && choice == _q.answerIndex,
      skipped: skipped,
      timeTakenS: max(1, _watch.elapsed.inSeconds),
      answeredAt: DateTime.now(),
      appWeek: _appWeek,
    ));
  }

  void _choose(int i) {
    if (_answered) return;
    _record(skipped: false, choice: i);
    setState(() => _selected = i);
  }

  void _skip() {
    if (_answered) return;
    _record(skipped: true);
    _next();
  }

  Future<void> _next() async {
    if (_index + 1 >= _questions.length) {
      await _save();
      if (!mounted) return;
      Navigator.of(context).pushReplacement(MaterialPageRoute(
        builder: (_) => ResultsScreen(topic: widget.topic, attempts: _attempts),
      ));
      return;
    }
    setState(() {
      _index++;
      _selected = null;
    });
    _watch
      ..reset()
      ..start();
  }

  /// Saves answers once, whether the session is finished or left early.
  Future<void> _save() async {
    if (_saved || _attempts.isEmpty) return;
    _saved = true;
    await AppScope.of(context).recordSession(List.of(_attempts));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final q = _q;
    return PopScope(
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) _save();
      },
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.topic.topicName),
          bottom: PreferredSize(
            preferredSize: const Size.fromHeight(4),
            child: LinearProgressIndicator(value: (_index + 1) / _questions.length),
          ),
        ),
        body: ContentWidth(
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Row(
                children: [
                  Text('Question ${_index + 1} of ${_questions.length}',
                      style: theme.textTheme.labelLarge),
                  const Spacer(),
                  if (q.isAi)
                    Chip(
                      visualDensity: VisualDensity.compact,
                      avatar: const Icon(Icons.auto_awesome, size: 16),
                      label: Text(q.reviewStatus == ReviewStatus.approved
                          ? 'AI · teacher approved'
                          : 'AI · awaiting review'),
                    )
                  else
                    Chip(
                      visualDensity: VisualDensity.compact,
                      label: Text([q.source.toUpperCase(), ?q.examYear?.toString()].join(' ')),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              Text(q.question, style: theme.textTheme.titleLarge),
              const SizedBox(height: 16),
              for (var i = 0; i < q.options.length; i++)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: _OptionButton(
                    letter: String.fromCharCode(65 + i),
                    text: q.options[i],
                    state: !_answered
                        ? _OptionState.idle
                        : i == q.answerIndex
                            ? _OptionState.correct
                            : i == _selected
                                ? _OptionState.wrong
                                : _OptionState.dimmed,
                    onTap: () => _choose(i),
                  ),
                ),
              if (_answered && _selected != null) ...[
                const SizedBox(height: 8),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _selected == q.answerIndex ? 'Correct!' : 'Not quite',
                          style: theme.textTheme.titleMedium,
                        ),
                        if (q.explanation.isNotEmpty) ...[
                          const SizedBox(height: 4),
                          Text(q.explanation),
                        ],
                      ],
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 16),
              Row(
                children: [
                  if (!_answered) TextButton(onPressed: _skip, child: const Text('Skip')),
                  const Spacer(),
                  if (_answered)
                    FilledButton(
                      onPressed: _next,
                      child: Text(_index + 1 >= _questions.length ? 'See results' : 'Next'),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

enum _OptionState { idle, correct, wrong, dimmed }

class _OptionButton extends StatelessWidget {
  const _OptionButton({
    required this.letter,
    required this.text,
    required this.state,
    required this.onTap,
  });

  final String letter;
  final String text;
  final _OptionState state;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (border, fill, icon) = switch (state) {
      _OptionState.idle => (scheme.outlineVariant, null, null),
      _OptionState.correct => (
          const Color(0xFF2E8B57),
          const Color(0xFF2E8B57).withValues(alpha: 0.12),
          Icons.check_circle,
        ),
      _OptionState.wrong => (scheme.error, scheme.error.withValues(alpha: 0.10), Icons.cancel),
      _OptionState.dimmed => (scheme.outlineVariant, null, null),
    };
    return Material(
      color: fill ?? Colors.transparent,
      shape: RoundedRectangleBorder(
        side: BorderSide(color: border, width: state == _OptionState.idle ? 1 : 2),
        borderRadius: BorderRadius.circular(12),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: state == _OptionState.idle ? onTap : null,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
          child: Row(
            children: [
              Text('$letter.', style: const TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(width: 12),
              Expanded(
                child: Opacity(
                  opacity: state == _OptionState.dimmed ? 0.6 : 1,
                  child: Text(text),
                ),
              ),
              if (icon != null) Icon(icon, color: border),
            ],
          ),
        ),
      ),
    );
  }
}
