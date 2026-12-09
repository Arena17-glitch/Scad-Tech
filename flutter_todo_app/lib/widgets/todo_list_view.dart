import 'package:material_ui/material_ui.dart';

import '../models/todo_item.dart';
import 'todo_tile.dart';

/// Displays a scrollable list of tasks or a friendly empty state when none exist.
class TodoListView extends StatelessWidget {
  const TodoListView({
    super.key,
    required this.tasks,
    required this.onToggle,
    required this.onDelete,
  });

  final List<TodoItem> tasks;
  final ValueChanged<String> onToggle;
  final ValueChanged<String> onDelete;

  @override
  Widget build(BuildContext context) {
    if (tasks.isEmpty) {
      final colorScheme = Theme.of(context).colorScheme;
      final textTheme = Theme.of(context).textTheme;

      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.check_circle_outline,
                size: 64,
                color: colorScheme.outline,
              ),
              const SizedBox(height: 12),
              Text(
                'No tasks yet. Add one to get started!',
                textAlign: TextAlign.center,
                style: textTheme.bodyLarge?.copyWith(
                  color: colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
      );
    }

    return ListView.builder(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      itemCount: tasks.length,
      itemBuilder: (context, index) {
        final task = tasks[index];
        return TodoTile(
          key: ValueKey(task.id),
          task: task,
          onToggle: () => onToggle(task.id),
          onDelete: () => onDelete(task.id),
        );
      },
    );
  }
}
