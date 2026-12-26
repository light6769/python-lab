import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from todo_list import TodoError, TodoStore, format_task, main, parse_due


class TodoStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "todos.json"
        self.store = TodoStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_assigns_incrementing_ids(self):
        first = self.store.add("Write report")
        second = self.store.add("Book flight")
        self.assertEqual((first.id, second.id), (1, 2))
        self.assertFalse(first.done)
        self.assertEqual(first.priority, "medium")

    def test_add_rejects_empty_title_and_bad_priority(self):
        with self.assertRaises(TodoError):
            self.store.add("   ")
        with self.assertRaises(TodoError):
            self.store.add("Task", priority="urgent")

    def test_tags_are_normalised_and_deduplicated(self):
        task = self.store.add("Study", tags=[" Work ", "work", "Exam", ""])
        self.assertEqual(task.tags, ["exam", "work"])

    def test_due_date_validation(self):
        self.assertEqual(parse_due("2027-01-15"), "2027-01-15")
        self.assertIsNone(parse_due(None))
        for bad in ("15-01-2027", "2027-13-01", "tomorrow"):
            with self.assertRaises(TodoError):
                parse_due(bad)

    def test_save_and_reload_round_trip(self):
        self.store.add("Persist me", priority="high", due="2027-02-01", tags=["home"])
        self.store.save()
        reloaded = TodoStore(self.path)
        self.assertEqual(len(reloaded.tasks), 1)
        task = reloaded.tasks[0]
        self.assertEqual(
            (task.title, task.priority, task.due, task.tags),
            ("Persist me", "high", "2027-02-01", ["home"]),
        )
        # The file on disk is plain, readable JSON.
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["next_id"], 2)

    def test_ids_are_never_reused_after_delete(self):
        self.store.add("One")
        two = self.store.add("Two")
        self.store.delete(two.id)
        self.store.save()
        reloaded = TodoStore(self.path)
        self.assertEqual(reloaded.add("Three").id, 3)

    def test_complete_and_reopen(self):
        task = self.store.add("Finish")
        self.store.complete(task.id)
        self.assertTrue(task.done)
        self.assertIsNotNone(task.completed_at)
        # Completing twice keeps the original timestamp.
        stamp = task.completed_at
        self.store.complete(task.id)
        self.assertEqual(task.completed_at, stamp)
        self.store.reopen(task.id)
        self.assertFalse(task.done)
        self.assertIsNone(task.completed_at)

    def test_missing_task_raises(self):
        for action in (self.store.get, self.store.complete, self.store.delete):
            with self.assertRaises(TodoError):
                action(99)

    def test_list_sorts_open_high_priority_first(self):
        self.store.add("Low open", priority="low")
        done = self.store.add("High done", priority="high")
        self.store.complete(done.id)
        self.store.add("High open", priority="high")
        self.store.add("Medium open", priority="medium")
        titles = [t.title for t in self.store.list_tasks()]
        self.assertEqual(
            titles, ["High open", "Medium open", "Low open", "High done"]
        )

    def test_list_filters(self):
        self.store.add("Buy milk", priority="low", tags=["shop"])
        done = self.store.add("Buy tickets", priority="high", tags=["travel"])
        self.store.complete(done.id)
        self.store.add("Call bank", priority="high", tags=["shop"])

        self.assertEqual(
            [t.title for t in self.store.list_tasks(status="open")],
            ["Call bank", "Buy milk"],
        )
        self.assertEqual(
            [t.title for t in self.store.list_tasks(status="done")], ["Buy tickets"]
        )
        self.assertEqual(
            [t.title for t in self.store.list_tasks(priority="high")],
            ["Call bank", "Buy tickets"],
        )
        self.assertEqual(
            [t.title for t in self.store.list_tasks(tag="SHOP")],
            ["Call bank", "Buy milk"],
        )
        self.assertEqual(
            [t.title for t in self.store.list_tasks(search="buy")],
            ["Buy milk", "Buy tickets"],
        )
        with self.assertRaises(TodoError):
            self.store.list_tasks(status="later")

    def test_clear_done_and_stats(self):
        self.store.add("Open high", priority="high", due="2020-01-01")
        done = self.store.add("Finished", due="2020-01-01")
        self.store.complete(done.id)
        self.store.add("Open later", due="2999-01-01")

        stats = self.store.stats(today=date(2026, 12, 26))
        self.assertEqual(
            stats,
            {"total": 3, "open": 2, "done": 1, "overdue": 1, "high_priority_open": 1},
        )
        self.assertEqual(self.store.clear_done(), 1)
        self.assertEqual(len(self.store.tasks), 2)
        self.assertEqual(self.store.clear_done(), 0)

    def test_overdue_and_formatting(self):
        task = self.store.add("Late", priority="high", due="2020-05-01", tags=["work"])
        self.assertTrue(task.is_overdue(date(2020, 5, 2)))
        self.assertFalse(task.is_overdue(date(2020, 5, 1)))
        line = format_task(task, today=date(2020, 5, 2))
        self.assertIn("[ ] #1", line)
        self.assertIn("OVERDUE", line)
        self.assertIn("#work", line)
        self.store.complete(task.id)
        self.assertFalse(task.is_overdue(date(2020, 5, 2)))

    def test_corrupt_file_is_reported_not_overwritten(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(TodoError):
            TodoStore(self.path)
        self.path.write_text('{"tasks": "nope"}', encoding="utf-8")
        with self.assertRaises(TodoError):
            TodoStore(self.path)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = str(Path(self.tmp.name) / "cli.json")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return main(["--file", self.file, *args])

    def test_full_cli_flow(self):
        self.assertEqual(self.run_cli("add", "First task", "-p", "high"), 0)
        self.assertEqual(self.run_cli("add", "Second task", "-t", "home"), 0)
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("done", "1"), 0)
        self.assertEqual(self.run_cli("stats"), 0)
        self.assertEqual(self.run_cli("undone", "1"), 0)
        self.assertEqual(self.run_cli("delete", "2"), 0)
        self.assertEqual(self.run_cli("clear-done"), 0)
        store = TodoStore(self.file)
        self.assertEqual([t.title for t in store.tasks], ["First task"])

    def test_cli_errors_return_nonzero(self):
        self.assertEqual(self.run_cli("done", "42"), 1)
        self.assertEqual(self.run_cli("add", "Bad date", "-d", "next week"), 1)


if __name__ == "__main__":
    unittest.main()
