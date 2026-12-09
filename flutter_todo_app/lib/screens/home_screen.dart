import 'package:material_ui/material_ui.dart';

import '../state/todo_controller.dart';
import '../widgets/add_task_sheet.dart';
import '../widgets/task_counter_bar.dart';
import '../widgets/todo_list_view.dart';

/// Main application shell that owns [TodoController] and hosts team UI sections.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final TodoController _controller = TodoController();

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
