import 'package:material_ui/material_ui.dart';

/// Displays live task statistics (total, pending, completed) and progress.
class TaskCounterBar extends StatelessWidget {
  const TaskCounterBar({
    super.key,
    required this.totalCount,
    required this.completedCount,
    required this.pendingCount,
  });

  final int totalCount;
  final int completedCount;
  final int pendingCount;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final textTheme = Theme.of(context).textTheme;
    final progress = totalCount == 0 ? 0.0 : completedCount / totalCount;

    return Container(
      margin: const EdgeInsets.fromLTRB(16, 12, 16, 4),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: colorScheme.outlineVariant),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              Expanded(
                child: _CounterStat(
                  key: const Key('counter_total'),
                  label: 'Total',
                  count: totalCount,
                  accentColor: colorScheme.primary,
                ),
              ),
              Expanded(
                child: _CounterStat(
                  key: const Key('counter_pending'),
                  label: 'Pending',
                  count: pendingCount,
                  accentColor: colorScheme.tertiary,
                ),
              ),
              Expanded(
                child: _CounterStat(
                  key: const Key('counter_completed'),
                  label: 'Completed',
                  count: completedCount,
                  accentColor: colorScheme.secondary,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: progress,
              minHeight: 6,
              backgroundColor: colorScheme.surfaceContainerHighest,
            ),
          ),
          const SizedBox(height: 6),
          Align(
            alignment: Alignment.centerRight,
            child: Text(
              '$completedCount of $totalCount completed',
              style: textTheme.labelSmall?.copyWith(
                color: colorScheme.onSurfaceVariant,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _CounterStat extends StatelessWidget {
  const _CounterStat({
    super.key,
    required this.label,
    required this.count,
    required this.accentColor,
  });

  final String label;
  final int count;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final colorScheme = Theme.of(context).colorScheme;

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          '$count',
          style: textTheme.titleLarge?.copyWith(
            fontWeight: FontWeight.bold,
            color: accentColor,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          label,
          style: textTheme.labelMedium?.copyWith(
            color: colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}
