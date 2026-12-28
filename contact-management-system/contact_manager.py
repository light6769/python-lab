#!/usr/bin/env python3
"""Contact Management System - manage contacts from the command line.

Contacts are stored in a plain JSON file, so the data is easy to inspect,
back up, or process with other tools. Writes are atomic: new content goes
to a temporary file in the same directory and is moved into place with
``os.replace``, so an interrupted write cannot leave a half-written file.

No external dependencies - Python 3.10+ standard library only.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_FILE = "contacts.json"
ENV_VAR = "CONTACT_FILE"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Optional leading +, then digits/spaces/dashes/parentheses; 7-15 digits total.
PHONE_ALLOWED_RE = re.compile(r"^\+?[\d\s\-()]+$")


class ContactError(Exception):
    """Raised for invalid input or a corrupt/unreadable contact file."""


@dataclass
class Contact:
    id: int
    name: str
    phone: str = ""
    email: str = ""
    group: str = ""
    notes: str = ""
    tags: list[str] = field(default_factory=list)
    favorite: bool = False


# --------------------------------------------------------------------------
# Validation / normalisation
# --------------------------------------------------------------------------

def clean_name(raw: str) -> str:
    name = " ".join(str(raw).split())
    if not name:
        raise ContactError("name must not be empty")
    if len(name) > 100:
        raise ContactError("name is too long (max 100 characters)")
    return name


def clean_email(raw: str) -> str:
    email = str(raw).strip().lower()
    if not email:
        return ""
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise ContactError(f"invalid email address: {raw!r}")
    return email


def clean_phone(raw: str) -> str:
    phone = str(raw).strip()
    if not phone:
        return ""
    if not PHONE_ALLOWED_RE.match(phone):
        raise ContactError(f"invalid phone number: {raw!r}")
    digits = re.sub(r"\D", "", phone)
    if not 7 <= len(digits) <= 15:
        raise ContactError(
            f"invalid phone number: {raw!r} (expected 7-15 digits)"
        )
    # Keep a leading + for international numbers, drop formatting noise
    # inside runs of spaces but preserve the user's grouping otherwise.
    return re.sub(r"\s+", " ", phone)


def phone_key(phone: str) -> str:
    """Digits-only key used for duplicate detection / search."""
    return re.sub(r"\D", "", phone or "")


def clean_group(raw: str) -> str:
    return " ".join(str(raw).split()).lower()


def clean_tags(raw) -> list[str]:
    """Normalise tags from a comma string or iterable: lower, dedup, sorted."""
    if raw is None:
        return []
    parts = raw.split(",") if isinstance(raw, str) else list(raw)
    tags = []
    for part in parts:
        tag = " ".join(str(part).split()).lower()
        if tag and tag not in tags:
            tags.append(tag)
    return sorted(tags)


def validate_contact_fields(name, phone, email) -> None:
    clean_name(name)
    clean_phone(phone)
    clean_email(email)
    if not str(phone).strip() and not str(email).strip():
        raise ContactError("a contact needs at least a phone number or an email")


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------

class ContactBook:
    """A JSON-backed collection of contacts with stable, never-reused IDs."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.contacts: list[Contact] = []
        self.next_id = 1
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ContactError(f"cannot read {self.path}: {exc}") from exc
        if not raw.strip():
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ContactError(
                f"{self.path} is not valid JSON ({exc}); refusing to overwrite it"
            ) from exc
        if not isinstance(data, dict) or not isinstance(data.get("contacts"), list):
            raise ContactError(f"{self.path} has an unexpected format; refusing to overwrite it")
        seen_ids: set[int] = set()
        for entry in data["contacts"]:
            contact = self._parse_entry(entry)
            if contact.id in seen_ids:
                raise ContactError(f"{self.path} contains duplicate id {contact.id}")
            seen_ids.add(contact.id)
            self.contacts.append(contact)
        stored_next = data.get("next_id")
        highest = max(seen_ids, default=0)
        if isinstance(stored_next, int) and stored_next > highest:
            self.next_id = stored_next
        else:
            self.next_id = highest + 1

    @staticmethod
    def _parse_entry(entry) -> Contact:
        if not isinstance(entry, dict):
            raise ContactError("contact file contains a non-object entry")
        try:
            contact_id = entry["id"]
            name = entry["name"]
        except KeyError as exc:
            raise ContactError(f"contact entry is missing {exc}") from exc
        if not isinstance(contact_id, int) or contact_id < 1:
            raise ContactError(f"invalid contact id: {contact_id!r}")
        phone = str(entry.get("phone", ""))
        email = str(entry.get("email", ""))
        validate_contact_fields(name, phone, email)
        return Contact(
            id=contact_id,
            name=clean_name(name),
            phone=clean_phone(phone),
            email=clean_email(email),
            group=clean_group(str(entry.get("group", ""))),
            notes=str(entry.get("notes", "")),
            tags=clean_tags(entry.get("tags", [])),
            favorite=bool(entry.get("favorite", False)),
        )

    def save(self) -> None:
        payload = {
            "next_id": self.next_id,
            "contacts": [asdict(c) for c in self.contacts],
        }
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        directory = self.path.parent if str(self.path.parent) else Path(".")
        directory.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(directory), prefix=".contacts-", suffix=".tmp"
        )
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

    # -- queries -----------------------------------------------------------

    def get(self, contact_id: int) -> Contact:
        for contact in self.contacts:
            if contact.id == contact_id:
                return contact
        raise ContactError(f"no contact with id {contact_id}")

    def search(self, query: str) -> list[Contact]:
        needle = query.strip().lower()
        if not needle:
            return list(self.contacts)
        digits = phone_key(query)
        results = []
        for c in self.contacts:
            haystacks = [c.name, c.email, c.group, c.notes, " ".join(c.tags)]
            if any(needle in h.lower() for h in haystacks):
                results.append(c)
            elif digits and digits in phone_key(c.phone):
                results.append(c)
        return results

    def filter(self, group=None, tag=None, favorites_only=False) -> list[Contact]:
        results = list(self.contacts)
        if group:
            wanted = clean_group(group)
            results = [c for c in results if c.group == wanted]
        if tag:
            wanted_tag = clean_tags(tag)
            if wanted_tag:
                results = [c for c in results if wanted_tag[0] in c.tags]
        if favorites_only:
            results = [c for c in results if c.favorite]
        return results

    # -- mutations ---------------------------------------------------------

    def _check_duplicates(self, phone: str, email: str, exclude_id=None) -> None:
        for c in self.contacts:
            if exclude_id is not None and c.id == exclude_id:
                continue
            if email and c.email == email:
                raise ContactError(f"email {email} already belongs to #{c.id} {c.name}")
            if phone and phone_key(c.phone) == phone_key(phone):
                raise ContactError(f"phone {phone} already belongs to #{c.id} {c.name}")

    def add(self, name, phone="", email="", group="", notes="",
            tags=None, favorite=False) -> Contact:
        validate_contact_fields(name, phone, email)
        contact = Contact(
            id=self.next_id,
            name=clean_name(name),
            phone=clean_phone(phone),
            email=clean_email(email),
            group=clean_group(group),
            notes=str(notes).strip(),
            tags=clean_tags(tags),
            favorite=bool(favorite),
        )
        self._check_duplicates(contact.phone, contact.email)
        self.contacts.append(contact)
        self.next_id += 1
        self.save()
        return contact

    def update(self, contact_id: int, **changes) -> Contact:
        contact = self.get(contact_id)
        allowed = {"name", "phone", "email", "group", "notes", "tags", "favorite"}
        unknown = set(changes) - allowed
        if unknown:
            raise ContactError(f"unknown field(s): {', '.join(sorted(unknown))}")
        merged = asdict(contact)
        for key, value in changes.items():
            if value is not None:
                merged[key] = value
        validate_contact_fields(merged["name"], merged["phone"], merged["email"])
        updated = Contact(
            id=contact.id,
            name=clean_name(merged["name"]),
            phone=clean_phone(merged["phone"]),
            email=clean_email(merged["email"]),
            group=clean_group(merged["group"]),
            notes=str(merged["notes"]).strip(),
            tags=clean_tags(merged["tags"]),
            favorite=bool(merged["favorite"]),
        )
        self._check_duplicates(updated.phone, updated.email, exclude_id=contact.id)
        self.contacts[self.contacts.index(contact)] = updated
        self.save()
        return updated

    def delete(self, contact_id: int) -> Contact:
        contact = self.get(contact_id)
        self.contacts.remove(contact)
        self.save()
        return contact

    # -- import / export ---------------------------------------------------

    def export_csv(self, path: str | Path) -> int:
        target = Path(path).expanduser()
        with target.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "name", "phone", "email", "group",
                             "tags", "favorite", "notes"])
            for c in sorted(self.contacts, key=lambda x: x.name.lower()):
                writer.writerow([c.id, c.name, c.phone, c.email, c.group,
                                 ";".join(c.tags),
                                 "yes" if c.favorite else "no", c.notes])
        return len(self.contacts)

    def export_vcard(self, path: str | Path) -> int:
        target = Path(path).expanduser()
        lines: list[str] = []
        for c in sorted(self.contacts, key=lambda x: x.name.lower()):
            lines.append("BEGIN:VCARD")
            lines.append("VERSION:3.0")
            lines.append(f"FN:{_vcard_escape(c.name)}")
            if c.phone:
                lines.append(f"TEL;TYPE=CELL:{c.phone}")
            if c.email:
                lines.append(f"EMAIL:{c.email}")
            if c.group:
                lines.append(f"ORG:{_vcard_escape(c.group)}")
            if c.tags:
                lines.append("CATEGORIES:" + ",".join(
                    _vcard_escape(t) for t in c.tags))
            if c.notes:
                lines.append(f"NOTE:{_vcard_escape(c.notes)}")
            lines.append("END:VCARD")
        target.write_text("\r\n".join(lines) + ("\r\n" if lines else ""),
                          encoding="utf-8")
        return len(self.contacts)

    def import_csv(self, path: str | Path) -> tuple[int, list[str]]:
        """Import name,phone,email[,group,notes,tags] rows.

        Returns (imported_count, error_messages). Invalid or duplicate
        rows are skipped and reported; valid rows are still imported.
        """
        source = Path(path).expanduser()
        if not source.exists():
            raise ContactError(f"file not found: {source}")
        imported = 0
        errors: list[str] = []
        with source.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None or "name" not in [
                (f or "").strip().lower() for f in reader.fieldnames
            ]:
                raise ContactError("CSV must have a header row including 'name'")
            # Normalise header names so Name/Phone/Email also work.
            reader.fieldnames = [(f or "").strip().lower()
                                 for f in reader.fieldnames]
            for line_no, row in enumerate(reader, start=2):
                if not row or not any((v or "").strip() for v in row.values()):
                    continue
                try:
                    tags_raw = (row.get("tags") or "").replace(";", ",")
                    self.add(
                        row.get("name") or "",
                        phone=row.get("phone") or "",
                        email=row.get("email") or "",
                        group=row.get("group") or "",
                        notes=row.get("notes") or "",
                        tags=tags_raw,
                        favorite=(row.get("favorite") or "").strip().lower()
                        in {"yes", "true", "1"},
                    )
                    imported += 1
                except ContactError as exc:
                    errors.append(f"line {line_no}: {exc}")
        return imported, errors


def _vcard_escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(",", "\\,")
            .replace(";", "\\;").replace("\n", "\\n"))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def format_contact(c: Contact) -> str:
    star = " *" if c.favorite else ""
    parts = [f"#{c.id} {c.name}{star}"]
    if c.phone:
        parts.append(c.phone)
    if c.email:
        parts.append(c.email)
    if c.group:
        parts.append(f"[{c.group}]")
    if c.tags:
        parts.append("tags: " + ", ".join(c.tags))
    return "  ".join(parts)


def format_detail(c: Contact) -> str:
    lines = [
        f"#{c.id} {c.name}" + (" (favorite)" if c.favorite else ""),
        f"  phone: {c.phone or '-'}",
        f"  email: {c.email or '-'}",
        f"  group: {c.group or '-'}",
        f"  tags:  {', '.join(c.tags) or '-'}",
        f"  notes: {c.notes or '-'}",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="contact_manager.py",
        description="Manage contacts stored in a JSON file.",
    )
    parser.add_argument(
        "--file", default=os.environ.get(ENV_VAR, DEFAULT_FILE),
        help=f"contact file (default: ${ENV_VAR} or {DEFAULT_FILE})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add a contact")
    p_add.add_argument("name")
    p_add.add_argument("-p", "--phone", default="")
    p_add.add_argument("-e", "--email", default="")
    p_add.add_argument("-g", "--group", default="")
    p_add.add_argument("-n", "--notes", default="")
    p_add.add_argument("-t", "--tags", default="", help="comma-separated tags")
    p_add.add_argument("--favorite", action="store_true")

    p_list = sub.add_parser("list", help="list contacts, name order")
    p_list.add_argument("-g", "--group", default=None)
    p_list.add_argument("-t", "--tag", default=None)
    p_list.add_argument("--favorites", action="store_true")

    p_search = sub.add_parser("search", help="search name/phone/email/group/tags/notes")
    p_search.add_argument("query")

    p_show = sub.add_parser("show", help="show one contact in detail")
    p_show.add_argument("id", type=int)

    p_update = sub.add_parser("update", help="update fields of a contact")
    p_update.add_argument("id", type=int)
    p_update.add_argument("--name", default=None)
    p_update.add_argument("-p", "--phone", default=None)
    p_update.add_argument("-e", "--email", default=None)
    p_update.add_argument("-g", "--group", default=None)
    p_update.add_argument("-n", "--notes", default=None)
    p_update.add_argument("-t", "--tags", default=None,
                          help="comma-separated tags (replaces existing)")
    fav = p_update.add_mutually_exclusive_group()
    fav.add_argument("--favorite", dest="favorite", action="store_true",
                     default=None)
    fav.add_argument("--no-favorite", dest="favorite", action="store_false")

    p_delete = sub.add_parser("delete", help="delete a contact")
    p_delete.add_argument("id", type=int)

    p_export = sub.add_parser("export", help="export to CSV or vCard (.vcf)")
    p_export.add_argument("path")

    p_import = sub.add_parser("import", help="import contacts from CSV")
    p_import.add_argument("path")

    sub.add_parser("stats", help="counts by group and favorites")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        book = ContactBook(args.file)

        if args.command == "add":
            c = book.add(args.name, phone=args.phone, email=args.email,
                         group=args.group, notes=args.notes, tags=args.tags,
                         favorite=args.favorite)
            print(f"Added {format_contact(c)}")

        elif args.command == "list":
            contacts = book.filter(group=args.group, tag=args.tag,
                                   favorites_only=args.favorites)
            contacts.sort(key=lambda c: c.name.lower())
            if not contacts:
                print("No contacts found.")
            for c in contacts:
                print(format_contact(c))
            if contacts:
                print(f"Total: {len(contacts)} contact(s)")

        elif args.command == "search":
            contacts = sorted(book.search(args.query),
                              key=lambda c: c.name.lower())
            if not contacts:
                print(f"No contacts match {args.query!r}.")
            for c in contacts:
                print(format_contact(c))

        elif args.command == "show":
            print(format_detail(book.get(args.id)))

        elif args.command == "update":
            changes = {k: getattr(args, k) for k in
                       ("name", "phone", "email", "group", "notes",
                        "tags", "favorite")}
            c = book.update(args.id, **changes)
            print(f"Updated {format_contact(c)}")

        elif args.command == "delete":
            c = book.delete(args.id)
            print(f"Deleted #{c.id} {c.name}")

        elif args.command == "export":
            if args.path.lower().endswith(".vcf"):
                count = book.export_vcard(args.path)
            else:
                count = book.export_csv(args.path)
            print(f"Exported {count} contact(s) to {args.path}")

        elif args.command == "import":
            imported, errors = book.import_csv(args.path)
            for error in errors:
                print(f"skipped {error}", file=sys.stderr)
            print(f"Imported {imported} contact(s), skipped {len(errors)} row(s)")

        elif args.command == "stats":
            groups: dict[str, int] = {}
            for c in book.contacts:
                key = c.group or "(no group)"
                groups[key] = groups.get(key, 0) + 1
            print(f"Total: {len(book.contacts)} contact(s)")
            print(f"Favorites: {sum(1 for c in book.contacts if c.favorite)}")
            for group in sorted(groups):
                print(f"  {group}: {groups[group]}")

    except ContactError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
