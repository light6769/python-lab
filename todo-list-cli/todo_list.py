#!/usr/bin/env python3
"""A small, dependency-free command-line todo list.

Tasks are stored as JSON so the data stays easy to inspect, back up, or
process with other tools. Writes are atomic: new content goes to a
temporary file in the same directory and is then moved over the old
file, so an interrupted write cannot leave a half-written task list.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

PRIORITIES = ("low", "medium", "high")
_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
DEFAULT_FILE = os.environ.get("TODO_FILE", "todos.json")


class TodoError(Exception):
    """Raised for user-facing errors (bad input, missing task, bad file)."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_due(value: str | None) -> str | None:
    """Validate an ISO due date (YYYY-MM-DD) and return it unchanged."""
    if value is None:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise TodoError(f"invalid due date {value!r}: use YYYY-MM-DD") from None
    if parsed.isoformat() != value:
        raise TodoError(f"invalid due date {value!r}: use YYYY-MM-DD")
    return value


@dataclass
class Task:
    id: int
    title: str
    priority: str = "medium"
    due: str | None = None
    tags: list[str] = field(default_factory=list)
    done: bool = False
    created_at: str = field(default_factory=_now)
    completed_at: str | None = None

    def is_overdue(self, today: date | None = None) -> bool:
        if self.done or self.due is None:
            return False
        return date.fromisoformat(self.due) < (today or date.today())


class TodoStore:
    """A JSON-backed collection of tasks with stable, never-reused IDs."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.tasks: list[Task] = []
        self.next_id = 1
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise TodoError(f"cannot read {self.path}: {exc}") from None
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
            raise TodoError(f"{self.path} is not a valid todo file")
        try:
            self.tasks = [Task(**item) for item in data["tasks"]]
        except TypeError as exc:
            raise TodoError(f"{self.path} contains an invalid task: {exc}") from None
        highest = max((t.id for t in self.tasks), default=0)
        stored = data.get("next_id")
        self.next_id = stored if isinstance(stored, int) and stored > highest else highest + 1

    def save(self) -> None:
        payload = {"next_id": self.next_id, "tasks": [asdict(t) for t in self.tasks]}
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        parent = self.path.parent if str(self.path.parent) else Path(".")
        parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=parent, prefix=".todos-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def get(self, task_id: int) -> Task:
        for task in self.tasks:
            if task.id == task_id:
                return task
        raise TodoError(f"no task with id {task_id}")

    def add(
        self,
        title: str,
        priority: str = "medium",
        due: str | None = None,
        tags: list[str] | None = None,
    ) -> Task:
        title = title.strip()
        if not title:
            raise TodoError("task title must not be empty")
        if priority not in PRIORITIES:
            raise TodoError(f"priority must be one of: {', '.join(PRIORITIES)}")
        clean_tags = sorted({t.strip().lower() for t in (tags or []) if t.strip()})
        task = Task(
            id=self.next_id,
            title=title,
            priority=priority,
            due=parse_due(due),
            tags=clean_tags,
        )
        self.next_id += 1
        self.tasks.append(task)
        return task

    def complete(self, task_id: int) -> Task:
        task = self.get(task_id)
        if not task.done:
            task.done = True
            task.completed_at = _now()
        return task

    def reopen(self, task_id: int) -> Task:
        task = self.get(task_id)
        task.done = False
        task.completed_at = None
        return task

    def delete(self, task_id: int) -> Task:
        task = self.get(task_id)
        self.tasks.remove(task)
        return task

    def clear_done(self) -> int:
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if not t.done]
        return before - len(self.tasks)

    def list_tasks(
        self,
        status: str = "all",
        priority: str | None = None,
        tag: str | None = None,
        search: str | None = None,
    ) -> list[Task]:
        tasks = list(self.tasks)
        if status == "open":
            tasks = [t for t in tasks if not t.done]
        elif status == "done":
            tasks = [t for t in tasks if t.done]
        elif status != "all":
            raise TodoError("status must be all, open, or done")
        if priority is not None:
            tasks = [t for t in tasks if t.priority == priority]
        if tag is not None:
            tasks = [t for t in tasks if tag.lower() in t.tags]
        if search:
            needle = search.lower()
            tasks = [t for t in tasks if needle in t.title.lower()]
        # Open work first, then highest priority, earliest due date, lowest id.
        return sorted(
            tasks,
            key=lambda t: (t.done, _PRIORITY_RANK[t.priority], t.due or "9999-12-31", t.id),
        )

    def stats(self, today: date | None = None) -> dict[str, int]:
        return {
            "total": len(self.tasks),
            "open": sum(1 for t in self.tasks if not t.done),
            "done": sum(1 for t in self.tasks if t.done),
            "overdue": sum(1 for t in self.tasks if t.is_overdue(today)),
            "high_priority_open": sum(
                1 for t in self.tasks if not t.done and t.priority == "high"
            ),
        }


def format_task(task: Task, today: date | None = None) -> str:
    mark = "x" if task.done else " "
    parts = [f"[{mark}] #{task.id:<3} ({task.priority:<6}) {task.title}"]
    if task.due:
        suffix = "  OVERDUE" if task.is_overdue(today) else ""
        parts.append(f"due {task.due}{suffix}")
    if task.tags:
        parts.append(" ".join(f"#{tag}" for tag in task.tags))
    return "  ".join(parts)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="todo_list.py",
        description="Manage a todo list stored as JSON.",
    )
    parser.add_argument(
        "--file",
        default=DEFAULT_FILE,
        help="task file to use (default: $TODO_FILE or todos.json)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a task")
    add.add_argument("title", help="task title")
    add.add_argument("-p", "--priority", choices=PRIORITIES, default="medium")
    add.add_argument("-d", "--due", help="due date, YYYY-MM-DD")
    add.add_argument("-t", "--tag", action="append", default=[], help="tag (repeatable)")

    listing = sub.add_parser("list", help="list tasks")
    listing.add_argument("--status", choices=("all", "open", "done"), default="all")
    listing.add_argument("-p", "--priority", choices=PRIORITIES)
    listing.add_argument("-t", "--tag")
    listing.add_argument("-s", "--search", help="only titles containing this text")

    for name, help_text in (
        ("done", "mark a task as done"),
        ("undone", "reopen a completed task"),
        ("delete", "delete a task"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("id", type=int, help="task id")

    sub.add_parser("clear-done", help="delete every completed task")
    sub.add_parser("stats", help="show task counts")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        store = TodoStore(args.file)

        if args.command == "add":
            task = store.add(args.title, args.priority, args.due, args.tag)
            store.save()
            print(f"Added #{task.id}: {task.title}")
        elif args.command == "list":
            tasks = store.list_tasks(args.status, args.priority, args.tag, args.search)
            if not tasks:
                print("No tasks match.")
            for task in tasks:
                print(format_task(task))
        elif args.command == "done":
            task = store.complete(args.id)
            store.save()
            print(f"Done #{task.id}: {task.title}")
        elif args.command == "undone":
            task = store.reopen(args.id)
            store.save()
            print(f"Reopened #{task.id}: {task.title}")
        elif args.command == "delete":
            task = store.delete(args.id)
            store.save()
            print(f"Deleted #{task.id}: {task.title}")
        elif args.command == "clear-done":
            removed = store.clear_done()
            store.save()
            print(f"Removed {removed} completed task(s).")
        elif args.command == "stats":
            for key, value in store.stats().items():
                print(f"{key.replace('_', ' ')}: {value}")
    except TodoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
