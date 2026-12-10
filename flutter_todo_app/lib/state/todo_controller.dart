import 'dart:async';
import 'dart:collection';

import 'package:flutter/foundation.dart';

import '../models/todo_item.dart';
import '../services/todo_storage.dart';

/// Manages the to-do list state, persists updates, and notifies listeners.
class TodoController extends ChangeNotifier {
  TodoController({this.storage});

  final TodoStorage? storage;
  final List<TodoItem> _tasks = [];
  int _nextId = 0;
  bool _disposed = false;
  Future<void> _saveQueue = Future<void>.value();

  /// Read-only view of all current tasks.
  UnmodifiableListView<TodoItem> get tasks => UnmodifiableListView(_tasks);

  /// Total number of tasks.
  int get totalCount => _tasks.length;

  /// Number of tasks marked as completed.
  int get completedCount => _tasks.where((task) => task.isCompleted).length;

  /// Number of tasks still pending completion.
  int get pendingCount => totalCount - completedCount;

  /// Future completing once all queued save operations have finished.
  Future<void> get pendingSave => _saveQueue;

  /// Loads persisted tasks from storage and merges any added in-memory tasks.
  Future<void> loadTasks() async {
    final storage = this.storage;
    if (storage == null) return;

    final loaded = await storage.loadTasks();
    if (_disposed) return;

    if (loaded.isEmpty) return;

    final loadedIds = loaded.map((task) => task.id).toSet();
    final pendingLocalTasks =
        _tasks.where((task) => !loadedIds.contains(task.id)).toList();

    _tasks
      ..clear()
      ..addAll(loaded)
      ..addAll(pendingLocalTasks);

    notifyListeners();

    if (pendingLocalTasks.isNotEmpty) {
      _persist();
    }
  }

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
    _persist();
  }

  /// Toggles the completion status of the task matching [id].
  void toggleTask(String id) {
    final index = _tasks.indexWhere((task) => task.id == id);
    if (index == -1) return;

    final current = _tasks[index];
    _tasks[index] = current.copyWith(isCompleted: !current.isCompleted);
    notifyListeners();
    _persist();
  }

  /// Removes the task matching [id], if present.
  void deleteTask(String id) {
    final initialLength = _tasks.length;
    _tasks.removeWhere((task) => task.id == id);
    if (_tasks.length != initialLength) {
      notifyListeners();
      _persist();
    }
  }

  void _persist() {
    final storage = this.storage;
    if (storage == null) return;

    final snapshot = List<TodoItem>.unmodifiable(_tasks);
    _saveQueue = _saveQueue
        .then((_) => storage.saveTasks(snapshot))
        .catchError((_) {});
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
