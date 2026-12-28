"""Tests for the Contact Management System. Run: python3 -m unittest -v"""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from contact_manager import (
    ContactBook,
    ContactError,
    clean_email,
    clean_name,
    clean_phone,
    clean_tags,
    main,
)


class BookTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "contacts.json"
        self.book = ContactBook(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def add_sample(self):
        self.book.add("Alice Example", phone="+977 981-0000001",
                      email="Alice@Example.com", group="Friends",
                      tags="college, close", favorite=True)
        self.book.add("Bob Example", phone="9810000002",
                      email="bob@example.com", group="work", notes="Designer")
        self.book.add("Carol Example", email="carol@example.com")


class ValidationTests(unittest.TestCase):
    def test_name_collapses_whitespace(self):
        self.assertEqual(clean_name("  Alice   Example "), "Alice Example")

    def test_empty_name_rejected(self):
        with self.assertRaises(ContactError):
            clean_name("   ")

    def test_email_lowercased_and_validated(self):
        self.assertEqual(clean_email(" Alice@Example.COM "), "alice@example.com")
        self.assertEqual(clean_email(""), "")
        for bad in ("alice", "alice@", "alice@example", "a b@example.com"):
            with self.assertRaises(ContactError, msg=bad):
                clean_email(bad)

    def test_phone_validation(self):
        self.assertEqual(clean_phone("+977 981-0000001"), "+977 981-0000001")
        self.assertEqual(clean_phone(""), "")
        for bad in ("123", "call-me", "+977-abc", "1" * 16):
            with self.assertRaises(ContactError, msg=bad):
                clean_phone(bad)

    def test_tags_normalised_deduped_sorted(self):
        self.assertEqual(clean_tags("Work, college, WORK, ,close"),
                         ["close", "college", "work"])
        self.assertEqual(clean_tags(None), [])


class CrudTests(BookTestCase):
    def test_add_and_persist(self):
        self.add_sample()
        reloaded = ContactBook(self.path)
        self.assertEqual(len(reloaded.contacts), 3)
        alice = reloaded.get(1)
        self.assertEqual(alice.email, "alice@example.com")
        self.assertEqual(alice.group, "friends")
        self.assertEqual(alice.tags, ["close", "college"])
        self.assertTrue(alice.favorite)

    def test_contact_needs_phone_or_email(self):
        with self.assertRaises(ContactError):
            self.book.add("No Details")

    def test_duplicate_email_and_phone_rejected(self):
        self.add_sample()
        with self.assertRaises(ContactError):
            self.book.add("Copy", email="ALICE@example.com")
        # Same digits, different formatting is still a duplicate.
        with self.assertRaises(ContactError):
            self.book.add("Copy", phone="+9779810000001")

    def test_ids_never_reused_after_delete(self):
        self.add_sample()
        self.book.delete(2)
        new = self.book.add("Dave Example", email="dave@example.com")
        self.assertEqual(new.id, 4)
        reloaded = ContactBook(self.path)
        self.assertEqual(reloaded.next_id, 5)

    def test_update_fields_and_validation(self):
        self.add_sample()
        updated = self.book.update(2, group="Friends", tags="close",
                                   favorite=True)
        self.assertEqual(updated.group, "friends")
        self.assertEqual(updated.tags, ["close"])
        self.assertTrue(updated.favorite)
        with self.assertRaises(ContactError):
            self.book.update(2, email="alice@example.com")  # duplicate
        with self.assertRaises(ContactError):
            self.book.update(2, email="not-an-email")
        with self.assertRaises(ContactError):
            self.book.update(99, name="Ghost")

    def test_delete_missing_id(self):
        with self.assertRaises(ContactError):
            self.book.delete(42)

    def test_search_matches_name_phone_email_tag_notes(self):
        self.add_sample()
        self.assertEqual([c.name for c in self.book.search("alice")],
                         ["Alice Example"])
        self.assertEqual([c.name for c in self.book.search("9810000002")],
                         ["Bob Example"])
        self.assertEqual([c.name for c in self.book.search("designer")],
                         ["Bob Example"])
        self.assertEqual([c.name for c in self.book.search("college")],
                         ["Alice Example"])
        self.assertEqual(self.book.search("nobody"), [])

    def test_filters(self):
        self.add_sample()
        self.assertEqual(len(self.book.filter(group="FRIENDS")), 1)
        self.assertEqual(len(self.book.filter(tag="close")), 1)
        self.assertEqual(len(self.book.filter(favorites_only=True)), 1)


class StorageTests(BookTestCase):
    def test_corrupt_file_reported_not_overwritten(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ContactError):
            ContactBook(self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")

    def test_wrong_shape_reported(self):
        self.path.write_text(json.dumps({"people": []}), encoding="utf-8")
        with self.assertRaises(ContactError):
            ContactBook(self.path)

    def test_no_temp_files_left_behind(self):
        self.add_sample()
        leftovers = [p.name for p in Path(self.tmp.name).iterdir()
                     if p.name != "contacts.json"]
        self.assertEqual(leftovers, [])


class ImportExportTests(BookTestCase):
    def test_csv_export(self):
        self.add_sample()
        out = Path(self.tmp.name) / "out.csv"
        self.assertEqual(self.book.export_csv(out), 3)
        with out.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["name"], "Alice Example")
        self.assertEqual(rows[0]["tags"], "close;college")
        self.assertEqual(rows[0]["favorite"], "yes")

    def test_vcard_export(self):
        self.add_sample()
        out = Path(self.tmp.name) / "out.vcf"
        self.assertEqual(self.book.export_vcard(out), 3)
        text = out.read_text(encoding="utf-8")
        self.assertEqual(text.count("BEGIN:VCARD"), 3)
        self.assertIn("FN:Alice Example", text)
        self.assertIn("EMAIL:alice@example.com", text)

    def test_csv_import_skips_bad_rows(self):
        source = Path(self.tmp.name) / "in.csv"
        source.write_text(
            "name,phone,email,group\n"
            "Dave Example,9810000004,dave@example.com,work\n"
            "Bad Email,,not-an-email,\n"
            "Dave Again,,dave@example.com,\n",
            encoding="utf-8",
        )
        imported, errors = self.book.import_csv(source)
        self.assertEqual(imported, 1)
        self.assertEqual(len(errors), 2)
        self.assertEqual(self.book.contacts[0].group, "work")

    def test_import_missing_file_and_bad_header(self):
        with self.assertRaises(ContactError):
            self.book.import_csv(Path(self.tmp.name) / "nope.csv")
        bad = Path(self.tmp.name) / "bad.csv"
        bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
        with self.assertRaises(ContactError):
            self.book.import_csv(bad)


class CliTests(BookTestCase):
    def run_cli(self, *args):
        return main(["--file", str(self.path), *args])

    def test_cli_add_list_search_update_delete(self):
        self.assertEqual(self.run_cli(
            "add", "Alice Example", "-p", "+977 981-0000001",
            "-e", "alice@example.com", "-g", "friends"), 0)
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("search", "alice"), 0)
        self.assertEqual(self.run_cli("show", "1"), 0)
        self.assertEqual(self.run_cli("update", "1", "--favorite"), 0)
        self.assertEqual(self.run_cli("stats"), 0)
        self.assertEqual(self.run_cli("delete", "1"), 0)
        self.assertEqual(ContactBook(self.path).contacts, [])

    def test_cli_errors_return_1(self):
        self.assertEqual(self.run_cli("add", "No Details"), 1)
        self.assertEqual(self.run_cli("show", "99"), 1)
        self.assertEqual(self.run_cli("delete", "99"), 1)

    def test_cli_export_import_round_trip(self):
        self.add_sample()
        out = Path(self.tmp.name) / "round.csv"
        self.assertEqual(self.run_cli("export", str(out)), 0)
        other = Path(self.tmp.name) / "other.json"
        self.assertEqual(main(["--file", str(other), "import", str(out)]), 0)
        self.assertEqual(len(ContactBook(other).contacts), 3)


if __name__ == "__main__":
    unittest.main()
