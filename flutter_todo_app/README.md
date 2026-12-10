# My To-Do List (`todo_app`)

A Material 3 Flutter to-do list application built collaboratively across three feature branches.

## Features

- **Add Tasks**: Tap the floating action button (`+`) to open the `AddTaskSheet` modal bottom sheet, enter a task title, and submit (with empty-input validation and automatic whitespace trimming).
- **Live Task Counter Bar**: Real-time summary bar (`TaskCounterBar`) displaying **Total**, **Pending**, and **Completed** counts along with a completion progress indicator.
- **Task List & Actions**: Scrollable list (`TodoListView`) with an empty-state view when no tasks exist, tap/checkbox completion toggle with strikethrough styling, and delete via icon button or swipe-to-dismiss (`TodoTile`).
- **Persistent Storage**: Tasks are saved locally on-device (`SharedPreferences` via `TodoStorage`) so added and completed tasks stay across app restarts until deleted.

## Project Structure

```text
lib/
├── main.dart                     # App entry point and Material 3 theme (TodoApp)
├── models/
│   └── todo_item.dart            # Immutable TodoItem model with JSON & equality
├── services/
│   └── todo_storage.dart         # Local persistence via SharedPreferences
├── state/
│   └── todo_controller.dart      # ChangeNotifier state, persistence & task counts
├── screens/
│   └── home_screen.dart          # Main screen wiring counter, task list, and FAB
└── widgets/
    ├── add_task_sheet.dart       # Modal bottom sheet for creating tasks
    ├── task_counter_bar.dart     # Live total/pending/completed counter & progress bar
    ├── todo_list_view.dart       # Scrollable list & empty state
    └── todo_tile.dart            # Individual task card with toggle & delete

test/
├── todo_controller_test.dart     # Unit tests for TodoItem & TodoController
├── todo_list_test.dart           # Widget tests for TodoListView, TodoTile & HomeScreen
└── app_flow_test.dart            # End-to-end flow tests (add, validate, toggle, delete, counter)
```

## Team Division

| Role | Branch | Owned Files | Deliverable |
| :--- | :--- | :--- | :--- |
| Madhav | `feat/core-setup-and-state` | `main.dart`, `todo_item.dart`, `todo_controller.dart`, `home_screen.dart` (shell), `todo_controller_test.dart` | Flutter setup, data model, `ChangeNotifier` state & unit tests |
| Chirag | `feat/task-list-and-actions` | `todo_tile.dart`, `todo_list_view.dart`, `home_screen.dart` (list), `todo_list_test.dart` | Task list UI, complete toggle, delete action & widget tests |
| Arham | `feat/add-task-and-counter` | `task_counter_bar.dart`, `add_task_sheet.dart`, `home_screen.dart` (final), `app_flow_test.dart`, `README.md` | Add-task sheet, live task counter bar, E2E tests & README |

## Getting Started

1. **Install dependencies**:
   ```bash
   flutter pub get
   ```
2. **Run the app**:
   ```bash
   flutter run
   ```
3. **Analyze & run tests**:
   ```bash
   flutter analyze
   flutter test
   ```

