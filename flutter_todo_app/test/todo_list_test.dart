import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:todo_app/models/todo_item.dart';
import 'package:todo_app/screens/home_screen.dart';
import 'package:todo_app/state/todo_controller.dart';
import 'package:todo_app/widgets/todo_list_view.dart';
import 'package:todo_app/widgets/todo_tile.dart';

void main() {
  group('TodoListView & TodoTile', () {
    testWidgets('shows empty state when there are no tasks', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: TodoListView(
              tasks: const [],
              onToggle: (_) {},
              onDelete: (_) {},
            ),
          ),
        ),
      );

      expect(find.byIcon(Icons.check_circle_outline), findsOneWidget);
      expect(
        find.text('No tasks yet. Add one to get started!'),
        findsOneWidget,
      );
      expect(find.byType(TodoTile), findsNothing);
    });

    testWidgets('HomeScreen shows empty state initially', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: HomeScreen(),
        ),
      );

      expect(find.text('My To-Do List'), findsOneWidget);
      expect(
        find.text('No tasks yet. Add one to get started!'),
        findsOneWidget,
      );
    });

    testWidgets('renders multiple tasks in the list', (tester) async {
      final createdAt = DateTime(2026, 12, 9);
      final tasks = [
        TodoItem(id: '1', title: 'Buy groceries', createdAt: createdAt),
        TodoItem(id: '2', title: 'Walk the dog', createdAt: createdAt),
        TodoItem(id: '3', title: 'Read Flutter docs', createdAt: createdAt),
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: TodoListView(
              tasks: tasks,
              onToggle: (_) {},
              onDelete: (_) {},
            ),
          ),
        ),
      );

      expect(find.byType(TodoTile), findsNWidgets(3));
      expect(find.text('Buy groceries'), findsOneWidget);
      expect(find.text('Walk the dog'), findsOneWidget);
      expect(find.text('Read Flutter docs'), findsOneWidget);
    });

    testWidgets(
      'toggling completion updates checkbox and strikethrough styling',
      (tester) async {
        final controller = TodoController()..addTask('Write widget tests');
        addTearDown(controller.dispose);

        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: ListenableBuilder(
                listenable: controller,
                builder: (context, _) {
                  return TodoListView(
                    tasks: controller.tasks,
                    onToggle: controller.toggleTask,
                    onDelete: controller.deleteTask,
                  );
                },
              ),
            ),
          ),
        );

        var checkbox = tester.widget<Checkbox>(find.byType(Checkbox));
        var titleText = tester.widget<Text>(find.text('Write widget tests'));
        expect(checkbox.value, isFalse);
        expect(
          titleText.style?.decoration,
          isNot(TextDecoration.lineThrough),
        );

        await tester.tap(find.byType(Checkbox));
        await tester.pump();

        checkbox = tester.widget<Checkbox>(find.byType(Checkbox));
        titleText = tester.widget<Text>(find.text('Write widget tests'));
        expect(checkbox.value, isTrue);
        expect(titleText.style?.decoration, TextDecoration.lineThrough);

        await tester.tap(find.byType(ListTile));
        await tester.pump();

        checkbox = tester.widget<Checkbox>(find.byType(Checkbox));
        titleText = tester.widget<Text>(find.text('Write widget tests'));
        expect(checkbox.value, isFalse);
        expect(
          titleText.style?.decoration,
          isNot(TextDecoration.lineThrough),
        );
      },
    );

    testWidgets('tapping delete removes the task from the list', (tester) async {
      final controller = TodoController()
        ..addTask('First task')
        ..addTask('Second task');
      addTearDown(controller.dispose);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ListenableBuilder(
              listenable: controller,
              builder: (context, _) {
                return TodoListView(
                  tasks: controller.tasks,
                  onToggle: controller.toggleTask,
                  onDelete: controller.deleteTask,
                );
              },
            ),
          ),
        ),
      );

      expect(find.text('First task'), findsOneWidget);
      expect(find.text('Second task'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.delete_outline).first);
      await tester.pump();

      expect(find.text('First task'), findsNothing);
      expect(find.text('Second task'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.delete_outline).first);
      await tester.pump();

      expect(find.text('Second task'), findsNothing);
      expect(
        find.text('No tasks yet. Add one to get started!'),
        findsOneWidget,
      );
    });
  });
}
