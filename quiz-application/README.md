# Quiz Application

**Python Lab Project**

A command-line quiz driven by a plain JSON question bank. Questions,
choices, categories, and difficulties all live in `questions.json`, so
adding a quiz means editing data, not code. Runs can filter by category
or difficulty, shuffle questions and choices, enforce a per-question
time limit, and save results to a history file.

## Features

- JSON question bank (18 questions included: Python, science,
  geography, history) with strict validation — duplicate choices,
  out-of-range answer indexes, and unknown difficulties are rejected
  with a clear message instead of crashing mid-quiz
- Filter by `--category` and `--difficulty`, cap with `--count`
- Questions and choices are shuffled; `--seed` makes a quiz
  reproducible, `--no-shuffle` keeps bank order
- Optional per-question `--time-limit`; a late answer counts as timed
  out even if it would have been correct
- Scoring by difficulty (easy 1 pt, medium 2 pts, hard 3 pts), best
  streak, grade, per-category breakdown, and a review list of missed
  questions with the correct answers and explanations
- Result history saved to `quiz-history.json` (atomic writes), with a
  `history` command showing attempts and best score
- No dependencies — Python 3 standard library only
- Unit tests covering validation, selection, scoring, timeouts,
  history storage, and the CLI

## Usage

```bash
# Play (all questions, shuffled)
python3 quiz.py play

# A short Python-only quiz, reproducible with a seed
python3 quiz.py play --category python --count 5 --seed 3

# Hard questions only, 15 seconds each
python3 quiz.py play --difficulty hard --time-limit 15

# Inspect the bank and past results
python3 quiz.py categories
python3 quiz.py validate
python3 quiz.py history
```

Example session:

```text
$ python3 quiz.py play --category python --count 2 --seed 3
Quiz: 2 question(s). Good luck!

Question 1/2 [python · easy · 1 pt]
Which keyword defines a function in Python?
  1. def
  2. lambda only
  3. function
  4. func
Your answer (number, or 'q' to quit): 1
Correct!
  Functions are defined with def; lambda creates small anonymous functions.

Question 2/2 [python · medium · 2 pts]
Which of these is immutable in Python?
  1. set
  2. list
  3. dict
  4. tuple
Your answer (number, or 'q' to quit): 4
Correct!
  Tuples cannot be changed after creation; lists, dicts and sets can.

--- Result ---
Score: 3/3 points (2/2 correct, 100%)
Grade: Excellent  Best streak: 2
  python: 2/2
Saved to quiz-history.json
```

## Writing your own question bank

A bank is a JSON list (or an object with a `questions` list). Each
entry needs `question`, at least two unique `choices`, and `answer` —
the zero-based index of the correct choice. `category`, `difficulty`
(`easy` / `medium` / `hard`), and `explanation` are optional:

```json
[
  {
    "question": "What is 2 + 2?",
    "choices": ["3", "4", "5"],
    "answer": 1,
    "category": "math",
    "difficulty": "easy",
    "explanation": "2 + 2 = 4."
  }
]
```

Then run it with `python3 quiz.py --bank my-questions.json play`, and
check it first with `python3 quiz.py --bank my-questions.json validate`.

Use `--history PATH` (or the `QUIZ_HISTORY` environment variable) to
keep results somewhere else, and `--no-save` to skip saving a run.

## Commands

| Command | Description |
|---|---|
| `play [--category NAME] [--difficulty easy\|medium\|hard] [--count N] [--time-limit SECONDS] [--seed N] [--no-shuffle] [--no-save]` | Play a quiz |
| `categories` | List categories, difficulties, and counts in the bank |
| `validate` | Check the question bank is valid |
| `history` | Show past results and best score |

Global options `--bank PATH` and `--history PATH` go before the command.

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
