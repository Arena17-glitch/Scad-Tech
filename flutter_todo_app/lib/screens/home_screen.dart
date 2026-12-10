import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../services/todo_storage.dart';
import '../state/todo_controller.dart';
import '../widgets/add_task_sheet.dart';
import '../widgets/task_counter_bar.dart';
import '../widgets/todo_list_view.dart';

/// Main application shell that owns [TodoController] and hosts team UI sections.
class HomeScreen extends StatefulWidget {
  const HomeScreen({
    super.key,
    this.storage,
  });

  final TodoStorage? storage;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late final TodoController _controller;

  @override
  void initState() {
    super.initState();
    _controller = TodoController(
      storage: widget.storage ?? const SharedPrefsTodoStorage(),
    );
    unawaited(_controller.loadTasks());
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('My To-Do List'),
      ),
      body: ListenableBuilder(
        listenable: _controller,
        builder: (context, _) {
          return Column(
            children: [
              TaskCounterBar(
                totalCount: _controller.totalCount,
                completedCount: _controller.completedCount,
                pendingCount: _controller.pendingCount,
              ),
              Expanded(
                child: TodoListView(
                  tasks: _controller.tasks,
                  onToggle: _controller.toggleTask,
                  onDelete: _controller.deleteTask,
                ),
              ),
            ],
          );
        },
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () => AddTaskSheet.show(
          context,
          onAdd: _controller.addTask,
        ),
        tooltip: 'Add task',
        child: const Icon(Icons.add),
      ),
    );
  }
}
