import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:todo_app/models/todo_item.dart';
import 'package:todo_app/services/todo_storage.dart';
import 'package:todo_app/state/todo_controller.dart';

void main() {
  group('TodoItem', () {
    test('copyWith updates only provided fields', () {
      final createdAt = DateTime(2026, 12, 9);
      final item = TodoItem(
        id: '1',
        title: 'Buy milk',
        createdAt: createdAt,
      );

      final toggled = item.copyWith(isCompleted: true);

      expect(toggled.id, '1');
      expect(toggled.title, 'Buy milk');
      expect(toggled.isCompleted, isTrue);
      expect(toggled.createdAt, createdAt);
    });

    test('toJson and fromJson round-trip preserves all fields', () {
      final createdAt = DateTime(2026, 12, 10, 11, 30);
      final item = TodoItem(
        id: '42',
        title: 'Persist tasks',
        isCompleted: true,
        createdAt: createdAt,
      );

      final restored = TodoItem.fromJson(item.toJson());

      expect(restored, item);
    });
  });

  group('TodoController', () {
    late TodoController controller;

    setUp(() {
      controller = TodoController();
    });

    tearDown(() {
      controller.dispose();
    });

    test('starts empty with zero counts', () {
      expect(controller.tasks, isEmpty);
      expect(controller.totalCount, 0);
      expect(controller.completedCount, 0);
      expect(controller.pendingCount, 0);
    });

    test('addTask trims whitespace and updates counts', () {
      var notifications = 0;
      controller.addListener(() => notifications += 1);

      controller.addTask('  Write Flutter tests  ');

      expect(controller.totalCount, 1);
      expect(controller.pendingCount, 1);
      expect(controller.completedCount, 0);
      expect(controller.tasks.single.title, 'Write Flutter tests');
      expect(controller.tasks.single.isCompleted, isFalse);
      expect(notifications, 1);
    });

    test('addTask ignores empty and whitespace-only titles', () {
      var notifications = 0;
      controller.addListener(() => notifications += 1);

      controller.addTask('');
      controller.addTask('    ');
      controller.addTask('\n\t ');

      expect(controller.tasks, isEmpty);
      expect(controller.totalCount, 0);
      expect(notifications, 0);
    });

    test('toggleTask flips completion status and updates counts', () {
      controller.addTask('Task A');
      controller.addTask('Task B');
      final taskId = controller.tasks.first.id;

      controller.toggleTask(taskId);

      expect(controller.tasks.first.isCompleted, isTrue);
      expect(controller.totalCount, 2);
      expect(controller.completedCount, 1);
      expect(controller.pendingCount, 1);

      controller.toggleTask(taskId);

      expect(controller.tasks.first.isCompleted, isFalse);
      expect(controller.completedCount, 0);
      expect(controller.pendingCount, 2);
    });

    test('toggleTask ignores unknown ids without notifying', () {
      controller.addTask('Task A');
      var notifications = 0;
      controller.addListener(() => notifications += 1);

      controller.toggleTask('non-existent-id');

      expect(controller.completedCount, 0);
      expect(notifications, 0);
    });

    test('deleteTask removes matching task and updates counts', () {
      controller.addTask('Task A');
      controller.addTask('Task B');
      final firstId = controller.tasks.first.id;
      controller.toggleTask(firstId);

      controller.deleteTask(firstId);

      expect(controller.totalCount, 1);
      expect(controller.completedCount, 0);
      expect(controller.pendingCount, 1);
      expect(controller.tasks.single.title, 'Task B');
    });

    test('deleteTask ignores unknown ids without notifying', () {
      controller.addTask('Task A');
      var notifications = 0;
      controller.addListener(() => notifications += 1);

      controller.deleteTask('non-existent-id');

      expect(controller.totalCount, 1);
      expect(notifications, 0);
    });

    test('tasks getter returns an unmodifiable list', () {
      controller.addTask('Task A');
      expect(
        () => controller.tasks.clear(),
        throwsUnsupportedError,
      );
    });

    test('persists tasks across controller instances until deleted', () async {
      SharedPreferences.setMockInitialValues({});
      const storage = SharedPrefsTodoStorage();

      final writer = TodoController(storage: storage);
      writer.addTask('Keep me');
      writer.addTask('Toggle me');
      writer.toggleTask(writer.tasks.last.id);
      await writer.pendingSave;
      writer.dispose();

      final reader = TodoController(storage: storage);
      await reader.loadTasks();

      expect(reader.totalCount, 2);
      expect(reader.pendingCount, 1);
      expect(reader.completedCount, 1);
      expect(reader.tasks[0].title, 'Keep me');
      expect(reader.tasks[0].isCompleted, isFalse);
      expect(reader.tasks[1].title, 'Toggle me');
      expect(reader.tasks[1].isCompleted, isTrue);

      reader.deleteTask(reader.tasks.first.id);
      await reader.pendingSave;
      reader.dispose();

      final afterDelete = TodoController(storage: storage);
      await afterDelete.loadTasks();

      expect(afterDelete.totalCount, 1);
      expect(afterDelete.tasks.single.title, 'Toggle me');
      afterDelete.dispose();
    });
  });
}
