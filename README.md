# Python Lab

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Projects](https://img.shields.io/badge/Projects-1%2F6%20complete-brightgreen.svg)](#projects)
[![Status](https://img.shields.io/badge/Status-Active-success.svg)](#roadmap)

Python fundamentals projects built as part of a **30 Days, 30 Projects** challenge. This repository focuses on clean core logic, command-line tools, data handling, and well-tested Python code using mostly the standard library.

## About

Each project in this repository is small, complete, and practical. Every project folder includes:

- Working source code
- A README with features, usage, and examples
- Tests where practical
- No unnecessary dependencies

## Projects

| Day | Project | Description | Status |
|---:|---|---|---|
| 1 | [Smart Calculator](smart-calculator/) | Safe expression calculator using Python `ast`, with functions, constants, history, REPL, and CLI mode | ✅ Done |
| 2 | Password Generator | Secure password generation with configurable length and character sets | ⏳ Planned |
| 3 | Todo List CLI | Command-line task manager with add, list, complete, and delete operations | ⏳ Planned |
| 4 | Expense Tracker | Track income and expenses with summaries and persistent storage | ⏳ Planned |
| 5 | Contact Management System | Create, search, update, and delete contacts | ⏳ Planned |
| 6 | Quiz Application | Interactive quiz with questions, scoring, and result summary | ⏳ Planned |

## Features

- Beginner-friendly but properly structured Python projects
- Standard-library-first approach
- Clear command-line interfaces
- Input validation and readable error messages
- Unit tests for core logic
- Documentation for every completed project

## Repository Structure

```text
python-lab/
├── README.md
├── LICENSE
├── .gitignore
└── smart-calculator/
    ├── README.md
    ├── calculator.py
    └── test_calculator.py
```

New project folders will be added as each day is completed.

## Getting Started

Clone the repository:

```bash
git clone https://github.com/light6769/python-lab.git
cd python-lab
```

Run the Smart Calculator:

```bash
cd smart-calculator
python3 calculator.py "sqrt(144) + 2**3"
```

Output:

```text
20
```

Start interactive mode:

```bash
python3 calculator.py
```

## Running Tests

Run the Smart Calculator tests:

```bash
cd smart-calculator
python3 -m unittest -v
```

Expected result:

```text
Ran 20 tests in 0.001s

OK
```

## Requirements

- Python 3.10 or newer
- No external packages for the completed Smart Calculator project

## Roadmap

- [x] Day 1 — Smart Calculator
- [ ] Day 2 — Password Generator
- [ ] Day 3 — Todo List CLI
- [ ] Day 4 — Expense Tracker
- [ ] Day 5 — Contact Management System
- [ ] Day 6 — Quiz Application

## Author

**light6769**

- GitHub: [@light6769](https://github.com/light6769)

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
