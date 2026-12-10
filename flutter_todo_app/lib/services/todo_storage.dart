import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../models/todo_item.dart';

/// Persistence contract for loading and saving to-do tasks.
abstract interface class TodoStorage {
  /// Loads all saved tasks, or returns an empty list if none are stored.
  Future<List<TodoItem>> loadTasks();

  /// Persists the complete [tasks] list.
  Future<void> saveTasks(List<TodoItem> tasks);
}

/// Stores to-do tasks locally as JSON using [SharedPreferences].
class SharedPrefsTodoStorage implements TodoStorage {
  const SharedPrefsTodoStorage();

  static const String _storageKey = 'todo_tasks_v1';

  @override
  Future<List<TodoItem>> loadTasks() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final rawJson = prefs.getString(_storageKey);
      if (rawJson == null || rawJson.isEmpty) {
        return const [];
      }

      final decoded = jsonDecode(rawJson);
      if (decoded is! List) {
        return const [];
      }

      final tasks = <TodoItem>[];
      for (final entry in decoded) {
        if (entry is Map<String, dynamic>) {
          tasks.add(TodoItem.fromJson(entry));
        } else if (entry is Map) {
          tasks.add(TodoItem.fromJson(Map<String, dynamic>.from(entry)));
        }
      }
      return tasks;
    } catch (_) {
      // Gracefully return empty if storage is unavailable (e.g. unmocked tests)
      // or if stored data is malformed.
      return const [];
    }
  }

  @override
  Future<void> saveTasks(List<TodoItem> tasks) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final payload = jsonEncode(tasks.map((task) => task.toJson()).toList());
      await prefs.setString(_storageKey, payload);
    } catch (_) {
      // Ignore storage errors when platform channel is unavailable in tests.
    }
  }
}
