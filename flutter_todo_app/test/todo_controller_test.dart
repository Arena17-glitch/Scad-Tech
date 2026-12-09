import 'package:flutter_test/flutter_test.dart';
import 'package:todo_app/models/todo_item.dart';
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
  });
}
