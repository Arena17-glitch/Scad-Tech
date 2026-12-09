import 'package:material_ui/material_ui.dart';

import '../state/todo_controller.dart';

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
      body: const Column(
        children: [
          // TODO: Person 3 counter
          Expanded(
            child: Center(
              // TODO: Person 2 list
              child: Text('Tasks will appear here'),
            ),
          ),
        ],
      ),
      // TODO: Person 3 FAB
    );
  }
}
