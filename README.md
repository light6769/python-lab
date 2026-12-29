# Python Lab

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A collection of small, complete Python projects focused on clean core
logic, command-line tools, data handling, and well-tested code using
mostly the standard library. Each project is practical, documented,
and runnable from a clean clone with no external packages.

## Projects

| Project | Description | Tests |
|---|---|---:|
| [Smart Calculator](smart-calculator/) | Safe expression calculator using Python `ast` — functions, constants, history, REPL and CLI mode, never `eval()` | 20 |
| [Password Generator](password-generator/) | Strong passwords and passphrases generated with the `secrets` module, with configurable length and character sets | 28 |
| [Todo List CLI](todo-list-cli/) | Task manager with priorities, due dates, and tags, stored in JSON with atomic writes | 15 |
| [Expense Tracker](expense-tracker/) | Personal spending tracker with categories, monthly totals, and CSV export; exact money handling with `Decimal` | 21 |
| [Contact Management System](contact-management-system/) | Contact CRUD with validation, duplicate protection, search, and CSV/vCard import/export | 23 |
| [Quiz Application](quiz-application/) | JSON question-bank quiz with categories, difficulties, shuffling, per-question timer, scoring, and result history | 23 |

## What each project includes

- Working source code, standard library only
- A README with features, usage, and an example session
- Unit tests for the core logic
- Input validation with readable error messages
- Safe storage where data is kept: plain JSON files and atomic writes

## Getting Started

Clone the repository:

```bash
git clone https://github.com/light6769/python-lab.git
cd python-lab
```

Try a project:

```bash
cd smart-calculator
python3 calculator.py "sqrt(144) + 2**3"
# 20

cd ../quiz-application
python3 quiz.py play --category python --count 5
```

## Running Tests

Each project folder is self-contained:

```bash
cd quiz-application
python3 -m unittest -v
```

## Repository Structure

```text
python-lab/
├── README.md
├── LICENSE
├── smart-calculator/
├── password-generator/
├── todo-list-cli/
├── expense-tracker/
├── contact-management-system/
└── quiz-application/
```

## Requirements

- Python 3.10 or newer
- No external packages

## Author

**light6769** — GitHub: [@light6769](https://github.com/light6769)

## License

This repository is licensed under the MIT License. See the
[LICENSE](LICENSE) file for details.
