import 'package:material_ui/material_ui.dart';

import 'screens/home_screen.dart';
import 'services/todo_storage.dart';

void main() {
  runApp(const TodoApp());
}

/// Root widget configuring Material 3 styling and the home screen.
class TodoApp extends StatelessWidget {
  const TodoApp({
    super.key,
    this.storage,
  });

  final TodoStorage? storage;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'My To-Do List',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorSchemeSeed: Colors.indigo,
        useMaterial3: true,
      ),
      home: HomeScreen(storage: storage),
    );
  }
}
