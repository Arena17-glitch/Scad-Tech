import 'dart:collection';

import 'package:flutter/foundation.dart';

import '../models/todo_item.dart';

/// Manages the to-do list state and notifies listeners on task updates.
class TodoController extends ChangeNotifier {
  final List<TodoItem> _tasks = [];
  int _nextId = 0;

  /// Read-only view of all current tasks.
  UnmodifiableListView<TodoItem> get tasks => UnmodifiableListView(_tasks);

  /// Total number of tasks.
  int get totalCount => _tasks.length;

  /// Number of tasks marked as completed.
  int get completedCount => _tasks.where((task) => task.isCompleted).length;

  /// Number of tasks still pending completion.
  int get pendingCount => totalCount - completedCount;

  /// Adds a new task after trimming whitespace; ignores empty titles.
  void addTask(String title) {
    final trimmedTitle = title.trim();
    if (trimmedTitle.isEmpty) return;

    final now = DateTime.now();
    _nextId += 1;
    _tasks.add(
      TodoItem(
        id: '${now.microsecondsSinceEpoch}-$_nextId',
        title: trimmedTitle,
        createdAt: now,
      ),
    );
    notifyListeners();
  }

  /// Toggles the completion status of the task matching [id].
  void toggleTask(String id) {
    final index = _tasks.indexWhere((task) => task.id == id);
    if (index == -1) return;

    final current = _tasks[index];
    _tasks[index] = current.copyWith(isCompleted: !current.isCompleted);
    notifyListeners();
  }

  /// Removes the task matching [id], if present.
  void deleteTask(String id) {
    final initialLength = _tasks.length;
    _tasks.removeWhere((task) => task.id == id);
    if (_tasks.length != initialLength) {
      notifyListeners();
    }
  }
}
