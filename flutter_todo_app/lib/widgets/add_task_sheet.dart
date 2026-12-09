import 'package:material_ui/material_ui.dart';

/// Modal bottom sheet allowing the user to enter and submit a new to-do task.
class AddTaskSheet extends StatefulWidget {
  const AddTaskSheet({
    super.key,
    required this.onAdd,
  });

  final ValueChanged<String> onAdd;

  /// Opens [AddTaskSheet] as a modal bottom sheet.
  static Future<void> show(
    BuildContext context, {
    required ValueChanged<String> onAdd,
  }) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (_) => AddTaskSheet(onAdd: onAdd),
    );
  }

  @override
  State<AddTaskSheet> createState() => _AddTaskSheetState();
}

class _AddTaskSheetState extends State<AddTaskSheet> {
  final TextEditingController _textController = TextEditingController();
  String? _errorText;

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  void _submit() {
    final trimmed = _textController.text.trim();
    if (trimmed.isEmpty) {
      setState(() {
        _errorText = 'Please enter a task title';
      });
      return;
    }

    widget.onAdd(trimmed);
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + bottomInset),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'New Task',
            style: textTheme.titleLarge,
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _textController,
            autofocus: true,
            textInputAction: TextInputAction.done,
            onChanged: (_) {
              if (_errorText != null) {
                setState(() {
                  _errorText = null;
                });
              }
            },
            onSubmitted: (_) => _submit(),
            decoration: InputDecoration(
              labelText: 'Task title',
              hintText: 'e.g. Buy groceries',
              border: const OutlineInputBorder(),
              errorText: _errorText,
            ),
          ),
          const SizedBox(height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              TextButton(
                onPressed: () => Navigator.of(context).pop(),
                child: const Text('Cancel'),
              ),
              const SizedBox(width: 8),
              FilledButton.icon(
                onPressed: _submit,
                icon: const Icon(Icons.check),
                label: const Text('Add Task'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
