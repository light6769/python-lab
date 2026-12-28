# Contact Management System

**Python Lab Project**

A command-line contact manager. Contacts are stored in a plain JSON
file, so the data is easy to inspect, back up, or process with other
tools. Writes are atomic: new content is written to a temporary file
and moved into place, so an interrupted write cannot leave a
half-written contact file behind.

## Features

- Add, list, show, update, and delete contacts — name, phone, email,
  group, tags, notes, and a favorite flag
- Validation: a contact needs a phone number or an email; emails are
  lowercased and checked, phone numbers must contain 7–15 digits
  (a leading `+` is kept for international numbers)
- Duplicate protection: the same email, or the same phone digits in
  different formatting, cannot be added twice
- Search across name, phone digits, email, group, tags, and notes
- Filter listings by group, tag, or favorites
- CSV export and import (invalid or duplicate import rows are skipped
  and reported, valid rows still import) and vCard (`.vcf`) export
  for phone address books
- Stable contact IDs that are never reused after a deletion
- Corrupt or invalid contact files are reported, never silently
  overwritten
- No dependencies — Python 3 standard library only
- Unit tests covering validation, CRUD, search, storage safety,
  import/export, and the CLI

## Usage

```bash
# Add contacts (at least a phone number or an email is required)
python3 contact_manager.py add "Alice Example" -p "+977 981-0000001" \
    -e alice@example.com -g friends -t "college,close" --favorite
python3 contact_manager.py add "Bob Example" -p 9810000002 \
    -e bob@example.com -g work -n Designer

# List, search, and inspect
python3 contact_manager.py list
python3 contact_manager.py list --group friends
python3 contact_manager.py list --favorites
python3 contact_manager.py search college
python3 contact_manager.py show 1
python3 contact_manager.py stats

# Update and delete
python3 contact_manager.py update 2 -g friends --favorite
python3 contact_manager.py delete 2

# Export and import
python3 contact_manager.py export contacts.csv
python3 contact_manager.py export contacts.vcf
python3 contact_manager.py import contacts.csv
```

Example session:

```text
$ python3 contact_manager.py add "Alice Example" -p "+977 981-0000001" -e alice@example.com -g friends -t "college,close" --favorite
Added #1 Alice Example *  +977 981-0000001  alice@example.com  [friends]  tags: close, college
$ python3 contact_manager.py add "Bob Example" -p 9810000002 -e bob@example.com -g work -n Designer
Added #2 Bob Example  9810000002  bob@example.com  [work]
$ python3 contact_manager.py list
#1 Alice Example *  +977 981-0000001  alice@example.com  [friends]  tags: close, college
#2 Bob Example  9810000002  bob@example.com  [work]
Total: 2 contact(s)
$ python3 contact_manager.py search college
#1 Alice Example *  +977 981-0000001  alice@example.com  [friends]  tags: close, college
$ python3 contact_manager.py export contacts.csv
Exported 2 contact(s) to contacts.csv
$ python3 contact_manager.py stats
Total: 2 contact(s)
Favorites: 1
  friends: 1
  work: 1
```

The exported CSV has `id,name,phone,email,group,tags,favorite,notes`
columns (tags joined with `;`):

```csv
id,name,phone,email,group,tags,favorite,notes
1,Alice Example,+977 981-0000001,alice@example.com,friends,close;college,yes,
2,Bob Example,9810000002,bob@example.com,work,,no,Designer
```

CSV import expects a header row including `name`; `phone`, `email`,
`group`, `tags`, `favorite`, and `notes` columns are optional.

## Where contacts are stored

By default contacts go to `contacts.json` in the current directory.
Use `--file PATH` (before the subcommand) or set the `CONTACT_FILE`
environment variable to keep separate files, for example one per
context:

```bash
python3 contact_manager.py --file ~/contacts-personal.json list
CONTACT_FILE=~/contacts-personal.json python3 contact_manager.py stats
```

## Commands

| Command | Description |
|---|---|
| `add NAME [-p PHONE] [-e EMAIL] [-g GROUP] [-n NOTES] [-t TAGS] [--favorite]` | Add a contact |
| `list [-g GROUP] [-t TAG] [--favorites]` | List contacts in name order |
| `search QUERY` | Search name, phone, email, group, tags, and notes |
| `show ID` | Show one contact in detail |
| `update ID [--name NAME] [-p PHONE] [-e EMAIL] [-g GROUP] [-n NOTES] [-t TAGS] [--favorite\|--no-favorite]` | Update fields of a contact |
| `delete ID` | Delete a contact |
| `export PATH` | Export to CSV, or vCard when PATH ends in `.vcf` |
| `import PATH` | Import contacts from a CSV file |
| `stats` | Totals by group and favorites |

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
