import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:todo_app/main.dart';
import 'package:todo_app/widgets/add_task_sheet.dart';
import 'package:todo_app/widgets/task_counter_bar.dart';
import 'package:todo_app/widgets/todo_tile.dart';

void main() {
  void expectCounters(
    WidgetTester tester, {
    required int total,
    required int pending,
    required int completed,
  }) {
    expect(
      find.descendant(
        of: find.byKey(const Key('counter_total')),
        matching: find.text('$total'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const Key('counter_pending')),
        matching: find.text('$pending'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const Key('counter_completed')),
        matching: find.text('$completed'),
      ),
      findsOneWidget,
    );
    expect(
      find.text('$completed of $total completed'),
      findsOneWidget,
    );
  }

  group('TodoApp E2E flows', () {
    testWidgets('starts with empty state and zeroed task counter bar', (
      tester,
    ) async {
      await tester.pumpWidget(const TodoApp());

      expect(find.text('My To-Do List'), findsOneWidget);
      expect(find.byType(TaskCounterBar), findsOneWidget);
      expectCounters(tester, total: 0, pending: 0, completed: 0);
      expect(
        find.text('No tasks yet. Add one to get started!'),
        findsOneWidget,
      );
      expect(find.byType(FloatingActionButton), findsOneWidget);
    });

    testWidgets(
      'validates empty input and allows cancelling add-task sheet',
      (tester) async {
        await tester.pumpWidget(const TodoApp());

        await tester.tap(find.byType(FloatingActionButton));
        await tester.pumpAndSettle();

        expect(find.byType(AddTaskSheet), findsOneWidget);
        expect(find.text('New Task'), findsOneWidget);

        // Submitting whitespace-only input shows validation error.
        await tester.enterText(find.byType(TextField), '   ');
        await tester.tap(find.text('Add Task'));
        await tester.pump();

        expect(find.text('Please enter a task title'), findsOneWidget);
        expect(find.byType(AddTaskSheet), findsOneWidget);

        // Typing clears the error, then cancelling closes the sheet.
        await tester.enterText(find.byType(TextField), 'Draft');
        await tester.pump();
        expect(find.text('Please enter a task title'), findsNothing);

        await tester.tap(find.text('Cancel'));
        await tester.pumpAndSettle();

        expect(find.byType(AddTaskSheet), findsNothing);
        expectCounters(tester, total: 0, pending: 0, completed: 0);
        expect(
          find.text('No tasks yet. Add one to get started!'),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'full flow: add, toggle completion, and delete tasks updates counter',
      (tester) async {
        await tester.pumpWidget(const TodoApp());

        // Add first task via Add Task button.
        await tester.tap(find.byType(FloatingActionButton));
        await tester.pumpAndSettle();
        await tester.enterText(find.byType(TextField), 'Buy groceries');
        await tester.tap(find.text('Add Task'));
        await tester.pumpAndSettle();

        expect(find.byType(AddTaskSheet), findsNothing);
        expect(find.text('Buy groceries'), findsOneWidget);
        expect(
          find.text('No tasks yet. Add one to get started!'),
          findsNothing,
        );
        expectCounters(tester, total: 1, pending: 1, completed: 0);

        // Add second task (with extra whitespace) via keyboard done action.
        await tester.tap(find.byType(FloatingActionButton));
        await tester.pumpAndSettle();
        await tester.enterText(find.byType(TextField), '  Walk the dog  ');
        await tester.testTextInput.receiveAction(TextInputAction.done);
        await tester.pumpAndSettle();

        expect(find.byType(AddTaskSheet), findsNothing);
        expect(find.text('Walk the dog'), findsOneWidget);
        expectCounters(tester, total: 2, pending: 2, completed: 0);

        // Complete first task via checkbox.
        await tester.tap(find.byType(Checkbox).first);
        await tester.pump();
        expectCounters(tester, total: 2, pending: 1, completed: 1);

        // Complete second task via tile tap.
        await tester.tap(find.text('Walk the dog'));
        await tester.pump();
        expectCounters(tester, total: 2, pending: 0, completed: 2);

        // Uncomplete first task.
        await tester.tap(find.byType(Checkbox).first);
        await tester.pump();
        expectCounters(tester, total: 2, pending: 1, completed: 1);

        // Delete first task via delete button.
        await tester.tap(find.byIcon(Icons.delete_outline).first);
        await tester.pump();
        expect(find.text('Buy groceries'), findsNothing);
        expect(find.text('Walk the dog'), findsOneWidget);
        expectCounters(tester, total: 1, pending: 0, completed: 1);

        // Delete remaining task via swipe-to-dismiss.
        await tester.drag(
          find.byType(TodoTile).first,
          const Offset(-500, 0),
        );
        await tester.pumpAndSettle();

        expect(find.text('Walk the dog'), findsNothing);
        expectCounters(tester, total: 0, pending: 0, completed: 0);
        expect(
          find.text('No tasks yet. Add one to get started!'),
          findsOneWidget,
        );
      },
    );
  });
}
