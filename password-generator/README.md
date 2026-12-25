# Password Generator

**Python Lab Project**

A command-line tool that generates strong random passwords and word
passphrases. All randomness comes from Python's `secrets` module, which is
backed by the operating system's cryptographically secure random number
generator — the ordinary `random` module is never used for password
material.

## Features

- Configurable length (4–256) and character classes: lowercase, uppercase,
  digits, and symbols
- Guarantees at least one character from every selected class, shuffled
  into random positions so the location leaks nothing
- `--exclude-ambiguous` drops look-alike characters (`0/O`, `1/l/I`) for
  passwords that have to be read aloud or typed by hand
- Passphrase mode: words picked uniformly from a built-in 1,024-word list,
  so each word adds exactly 10 bits of entropy
- Entropy-based strength estimate (`--strength`) for both modes
- Batch generation with `--count`; output is one password per line, ready
  to copy or pipe into another tool
- Clear errors for invalid options instead of silently weak output
- No dependencies — Python 3 standard library only
- Unit tests covering generation rules, passphrases, strength scoring,
  and the CLI

## Usage

```bash
# Default: 16 characters, all classes
python3 password_generator.py

# Longer password with a strength report
python3 password_generator.py --length 24 --strength

# Five passwords at once
python3 password_generator.py --count 5

# Letters and digits only, no look-alike characters
python3 password_generator.py --no-symbols --exclude-ambiguous

# Passphrase (6 words by default, ~60 bits of entropy)
python3 password_generator.py --passphrase --strength

# Longer passphrase with a digit appended
python3 password_generator.py --passphrase --words 8 --include-digit
```

Example output:

```text
$ python3 password_generator.py --length 20 --strength
Q0C-/PPLCB(6vuO.Lt0p
  strength: excellent (4/4, ~129.2 bits of entropy)

$ python3 password_generator.py --passphrase --strength
camp-humor-sugar-unknown-spell-warp
  strength: reasonable (2/4, ~60.0 bits of entropy)
```

## Options

| Option | Description |
|---|---|
| `-l`, `--length N` | Password length (default: 16) |
| `-n`, `--count N` | How many to generate (default: 1, max: 100) |
| `--no-lowercase` / `--no-uppercase` | Exclude that letter case |
| `--no-digits` / `--no-symbols` | Exclude digits or symbols |
| `--exclude-ambiguous` | Exclude `0 O 1 l I \|` |
| `--no-require-each` | Don't guarantee one character per class |
| `--passphrase` | Generate a word passphrase instead |
| `--words N` | Words per passphrase (default: 6) |
| `--separator S` | Passphrase separator (default: `-`) |
| `--capitalize` | Capitalize each passphrase word |
| `--include-digit` | Append a random digit to the passphrase |
| `--strength` | Print entropy and a 0–4 strength score |

## How strength is estimated

For a password drawn uniformly from a pool, entropy is
`length × log2(pool size)`. A passphrase from the 1,024-word list carries
`words × 10` bits (plus ~3.3 bits for an appended digit). Scores:
under 40 bits is *very weak*, 40–59 *weak*, 60–79 *reasonable*,
80–109 *strong*, and 110+ *excellent*. These figures describe the
generation process, so they only apply to passwords this tool produced
with the stated options — not to passwords a person made up.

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
