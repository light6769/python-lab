# Todo List CLI

**Python Lab Project**

A command-line todo list with priorities, due dates, and tags. Tasks are
stored in a plain JSON file, so the data is easy to inspect, back up, or
process with other tools. Writes are atomic — new content is written to a
temporary file and moved into place — so an interrupted write cannot
leave a half-written task list behind.

## Features

- Add, list, complete, reopen, and delete tasks
- Priorities (`low`, `medium`, `high`); open high-priority work lists first
- Optional due dates (`YYYY-MM-DD`) with overdue tasks flagged in listings
- Tags for grouping tasks, with filtering by tag, priority, status, or
  title search
- Stable task IDs that are never reused after a deletion, so a script or
  note referring to `#4` can never silently point at a different task
- `clear-done` to remove every completed task at once
- `stats` for total, open, done, overdue, and high-priority counts
- Corrupt or invalid task files are reported, never silently overwritten
- No dependencies — Python 3 standard library only
- Unit tests covering storage, sorting, filtering, dates, and the CLI

## Usage

```bash
# Add tasks (priority defaults to medium)
python3 todo_list.py add "Prepare slides" -p high -d 2026-12-28 -t work
python3 todo_list.py add "Buy groceries" -p low -t home
python3 todo_list.py add "Reply to email"

# List, complete, and summarise
python3 todo_list.py list
python3 todo_list.py done 3
python3 todo_list.py stats

# Filters
python3 todo_list.py list --status open
python3 todo_list.py list --priority high
python3 todo_list.py list --tag work
python3 todo_list.py list --search slides

# Reopen, delete, and clean up
python3 todo_list.py undone 3
python3 todo_list.py delete 2
python3 todo_list.py clear-done
```

Example session:

```text
$ python3 todo_list.py add "Prepare slides" -p high -d 2026-12-28 -t work
Added #1: Prepare slides
$ python3 todo_list.py add "Buy groceries" -p low -t home
Added #2: Buy groceries
$ python3 todo_list.py add "Reply to email"
Added #3: Reply to email
$ python3 todo_list.py done 3
Done #3: Reply to email
$ python3 todo_list.py list
[ ] #1   (high  ) Prepare slides  due 2026-12-28  #work
[ ] #2   (low   ) Buy groceries  #home
[x] #3   (medium) Reply to email
$ python3 todo_list.py stats
total: 3
open: 2
done: 1
overdue: 0
high priority open: 1
```

## Where tasks are stored

By default tasks go to `todos.json` in the current directory. Use
`--file PATH` (before the subcommand) or set the `TODO_FILE` environment
variable to keep separate lists, for example one per project:

```bash
python3 todo_list.py --file ~/work-todos.json list
TODO_FILE=~/work-todos.json python3 todo_list.py list
```

## Commands

| Command | Description |
|---|---|
| `add TITLE [-p PRIORITY] [-d YYYY-MM-DD] [-t TAG ...]` | Add a task |
| `list [--status all\|open\|done] [-p PRIORITY] [-t TAG] [-s TEXT]` | List tasks, open and high-priority first |
| `done ID` | Mark a task as done |
| `undone ID` | Reopen a completed task |
| `delete ID` | Delete a task |
| `clear-done` | Delete every completed task |
| `stats` | Show total, open, done, overdue, and high-priority counts |

## Run the tests

```bash
python3 -m unittest -v
```

## Requirements

- Python 3.10+
- No external packages

## Author

**light6769** — GitHub: [@light6769](https://github.com/light6769)

## License

This project is licensed under the MIT License. See the [LICENSE](../LICENSE) file for details.
