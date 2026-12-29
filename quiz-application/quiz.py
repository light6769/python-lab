#!/usr/bin/env python3
"""Quiz Application — a command-line quiz with a JSON question bank.

Questions live in a plain JSON file (``questions.json`` by default), so
adding a quiz is just editing data, not code. A run can filter by
category and difficulty, shuffle questions and choices, enforce a
per-question time limit, and save the result to a history file so
progress over time is visible.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DIFFICULTIES = ("easy", "medium", "hard")
POINTS = {"easy": 1, "medium": 2, "hard": 3}
DEFAULT_BANK = Path(__file__).with_name("questions.json")
DEFAULT_HISTORY = "quiz-history.json"


class QuizError(Exception):
    """Raised for invalid question banks or quiz configuration."""


@dataclass(frozen=True)
class Question:
    text: str
    choices: tuple[str, ...]
    answer: int  # index into choices
    category: str = "general"
    difficulty: str = "easy"
    explanation: str = ""

    @property
    def points(self) -> int:
        return POINTS[self.difficulty]

    @property
    def correct_choice(self) -> str:
        return self.choices[self.answer]


def validate_question(raw: object, position: int) -> Question:
    """Turn one raw bank entry into a Question, or raise QuizError."""
    where = f"question {position}"
    if not isinstance(raw, dict):
        raise QuizError(f"{where}: must be an object")
    text = raw.get("question")
    if not isinstance(text, str) or not text.strip():
        raise QuizError(f"{where}: 'question' must be a non-empty string")
    choices = raw.get("choices")
    if (
        not isinstance(choices, list)
        or len(choices) < 2
        or not all(isinstance(c, str) and c.strip() for c in choices)
    ):
        raise QuizError(f"{where}: 'choices' must list at least two options")
    if len(set(choices)) != len(choices):
        raise QuizError(f"{where}: choices must be unique")
    answer = raw.get("answer")
    if not isinstance(answer, int) or isinstance(answer, bool):
        raise QuizError(f"{where}: 'answer' must be the index of the correct choice")
    if not 0 <= answer < len(choices):
        raise QuizError(f"{where}: 'answer' index {answer} is out of range")
    difficulty = str(raw.get("difficulty", "easy")).lower()
    if difficulty not in DIFFICULTIES:
        raise QuizError(
            f"{where}: difficulty must be one of {', '.join(DIFFICULTIES)}"
        )
    category = str(raw.get("category", "general")).strip().lower() or "general"
    explanation = raw.get("explanation", "")
    if not isinstance(explanation, str):
        raise QuizError(f"{where}: 'explanation' must be a string")
    return Question(
        text=text.strip(),
        choices=tuple(c.strip() for c in choices),
        answer=answer,
        category=category,
        difficulty=difficulty,
        explanation=explanation.strip(),
    )


def load_questions(path: str | Path) -> list[Question]:
    """Load and validate a question bank JSON file."""
    path = Path(path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise QuizError(f"question bank not found: {path}") from None
    except OSError as exc:
        raise QuizError(f"cannot read question bank {path}: {exc}") from None
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise QuizError(f"{path} is not valid JSON: {exc}") from None
    if isinstance(data, dict):
        data = data.get("questions")
    if not isinstance(data, list) or not data:
        raise QuizError(f"{path}: expected a non-empty list of questions")
    return [validate_question(entry, i + 1) for i, entry in enumerate(data)]


def select_questions(
    questions: list[Question],
    *,
    category: str | None = None,
    difficulty: str | None = None,
    count: int | None = None,
    shuffle: bool = True,
    rng: random.Random | None = None,
) -> list[Question]:
    """Filter a bank down to one quiz, optionally shuffled and capped."""
    selected = list(questions)
    if category:
        wanted = category.strip().lower()
        selected = [q for q in selected if q.category == wanted]
    if difficulty:
        wanted_d = difficulty.strip().lower()
        if wanted_d not in DIFFICULTIES:
            raise QuizError(
                f"difficulty must be one of {', '.join(DIFFICULTIES)}"
            )
        selected = [q for q in selected if q.difficulty == wanted_d]
    if not selected:
        raise QuizError("no questions match that category/difficulty")
    if shuffle:
        (rng or random).shuffle(selected)
    if count is not None:
        if count < 1:
            raise QuizError("count must be at least 1")
        selected = selected[:count]
    return selected


@dataclass
class AnswerRecord:
    question: Question
    chosen: int | None  # index into the displayed choices, None = skipped/timeout
    correct: bool
    timed_out: bool
    seconds: float


@dataclass
class QuizResult:
    records: list[AnswerRecord] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.records)

    @property
    def correct_count(self) -> int:
        return sum(1 for r in self.records if r.correct)

    @property
    def score(self) -> int:
        return sum(r.question.points for r in self.records if r.correct)

    @property
    def max_score(self) -> int:
        return sum(r.question.points for r in self.records)

    @property
    def percentage(self) -> float:
        if not self.records:
            return 0.0
        return 100.0 * self.correct_count / self.total

    @property
    def best_streak(self) -> int:
        best = current = 0
        for record in self.records:
            current = current + 1 if record.correct else 0
            best = max(best, current)
        return best

    @property
    def grade(self) -> str:
        pct = self.percentage
        if pct >= 90:
            return "Excellent"
        if pct >= 75:
            return "Great"
        if pct >= 60:
            return "Good"
        if pct >= 40:
            return "Keep practicing"
        return "Keep going"

    def by_category(self) -> dict[str, tuple[int, int]]:
        """Map category -> (correct, total)."""
        stats: dict[str, list[int]] = {}
        for record in self.records:
            entry = stats.setdefault(record.question.category, [0, 0])
            entry[1] += 1
            if record.correct:
                entry[0] += 1
        return {name: (c, t) for name, (c, t) in sorted(stats.items())}

    def summary_lines(self) -> list[str]:
        lines = [
            f"Score: {self.score}/{self.max_score} points "
            f"({self.correct_count}/{self.total} correct, "
            f"{self.percentage:.0f}%)",
            f"Grade: {self.grade}  Best streak: {self.best_streak}",
        ]
        for name, (correct, total) in self.by_category().items():
            lines.append(f"  {name}: {correct}/{total}")
        missed = [r for r in self.records if not r.correct]
        if missed:
            lines.append("Review:")
            for record in missed:
                note = " (timed out)" if record.timed_out else ""
                lines.append(
                    f"  - {record.question.text}{note} "
                    f"Correct answer: {record.question.correct_choice}"
                )
        return lines

    def to_history_entry(self, when: datetime | None = None) -> dict:
        moment = when or datetime.now(timezone.utc)
        return {
            "date": moment.isoformat(timespec="seconds"),
            "correct": self.correct_count,
            "total": self.total,
            "score": self.score,
            "max_score": self.max_score,
            "percentage": round(self.percentage, 1),
            "categories": {
                name: {"correct": c, "total": t}
                for name, (c, t) in self.by_category().items()
            },
        }


def shuffled_choices(
    question: Question, rng: random.Random
) -> tuple[list[str], int]:
    """Return (displayed choices, index of the correct one)."""
    order = list(range(len(question.choices)))
    rng.shuffle(order)
    displayed = [question.choices[i] for i in order]
    return displayed, order.index(question.answer)


def run_quiz(
    questions: list[Question],
    *,
    time_limit: float | None = None,
    shuffle_choices_flag: bool = True,
    rng: random.Random | None = None,
    input_fn=input,
    output_fn=print,
    clock=time.monotonic,
) -> QuizResult:
    """Run a quiz interactively. Input/output/clock are injectable for tests."""
    rng = rng or random.Random()
    result = QuizResult()
    for number, question in enumerate(questions, start=1):
        if shuffle_choices_flag:
            displayed, correct_index = shuffled_choices(question, rng)
        else:
            displayed, correct_index = list(question.choices), question.answer
        output_fn(
            f"\nQuestion {number}/{len(questions)} "
            f"[{question.category} · {question.difficulty} · "
            f"{question.points} pt{'s' if question.points != 1 else ''}]"
        )
        output_fn(question.text)
        for i, choice in enumerate(displayed, start=1):
            output_fn(f"  {i}. {choice}")
        prompt = "Your answer (number, or 'q' to quit): "
        chosen: int | None = None
        timed_out = False
        started = clock()
        while True:
            try:
                raw = input_fn(prompt)
            except EOFError:
                raw = "q"
            elapsed = clock() - started
            if time_limit is not None and elapsed > time_limit:
                timed_out = True
                chosen = None
                break
            text = str(raw).strip().lower()
            if text == "q":
                output_fn("Quiz stopped early.")
                return result
            if text.isdigit() and 1 <= int(text) <= len(displayed):
                chosen = int(text) - 1
                break
            output_fn(f"Please enter a number from 1 to {len(displayed)}, or 'q'.")
        elapsed = clock() - started
        correct = chosen is not None and chosen == correct_index
        result.records.append(
            AnswerRecord(
                question=question,
                chosen=chosen,
                correct=correct,
                timed_out=timed_out,
                seconds=round(elapsed, 2),
            )
        )
        if timed_out:
            output_fn(
                f"Time's up ({time_limit:g}s). "
                f"Correct answer: {question.correct_choice}"
            )
        elif correct:
            output_fn("Correct!")
        else:
            output_fn(f"Not quite. Correct answer: {question.correct_choice}")
        if question.explanation:
            output_fn(f"  {question.explanation}")
    return result


def load_history(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise QuizError(f"cannot read history {path}: {exc}") from None
    if not isinstance(data, list):
        raise QuizError(f"{path}: history must be a JSON list")
    return data


def save_history(path: str | Path, entry: dict) -> list[dict]:
    """Append one result to the history file with an atomic write."""
    path = Path(path)
    history = load_history(path)
    history.append(entry)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return history


def bank_stats(questions: list[Question]) -> dict:
    categories: dict[str, int] = {}
    difficulties: dict[str, int] = {}
    for q in questions:
        categories[q.category] = categories.get(q.category, 0) + 1
        difficulties[q.difficulty] = difficulties.get(q.difficulty, 0) + 1
    return {
        "total": len(questions),
        "categories": dict(sorted(categories.items())),
        "difficulties": {d: difficulties.get(d, 0) for d in DIFFICULTIES},
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quiz.py", description="Command-line quiz with a JSON question bank."
    )
    parser.add_argument(
        "--bank", default=str(DEFAULT_BANK), help="question bank JSON file"
    )
    parser.add_argument(
        "--history",
        default=os.environ.get("QUIZ_HISTORY", DEFAULT_HISTORY),
        help="history JSON file (default: %(default)s)",
    )
    sub = parser.add_subparsers(dest="command")

    play = sub.add_parser("play", help="play a quiz (default)")
    play.add_argument("--category", help="only this category")
    play.add_argument("--difficulty", choices=DIFFICULTIES, help="only this difficulty")
    play.add_argument("--count", type=int, help="number of questions")
    play.add_argument(
        "--time-limit",
        type=float,
        default=None,
        help="seconds allowed per question (answers after it count as timed out)",
    )
    play.add_argument("--seed", type=int, help="seed for shuffling (reproducible quiz)")
    play.add_argument("--no-shuffle", action="store_true", help="keep bank order")
    play.add_argument(
        "--no-save", action="store_true", help="do not save the result to history"
    )

    sub.add_parser("categories", help="list categories and difficulties in the bank")
    sub.add_parser("validate", help="check the question bank is valid")
    sub.add_parser("history", help="show past quiz results")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "play"
    try:
        if command == "history":
            history = load_history(args.history)
            if not history:
                print("No quiz history yet. Play a quiz first.")
                return 0
            for entry in history:
                print(
                    f"{entry.get('date', '?')}  "
                    f"{entry.get('correct', 0)}/{entry.get('total', 0)} correct  "
                    f"{entry.get('score', 0)}/{entry.get('max_score', 0)} points  "
                    f"({entry.get('percentage', 0)}%)"
                )
            best = max(e.get("percentage", 0) for e in history)
            print(f"Attempts: {len(history)}  Best: {best}%")
            return 0

        questions = load_questions(args.bank)
        if command == "validate":
            print(f"OK: {len(questions)} valid question(s) in {args.bank}")
            return 0
        if command == "categories":
            stats = bank_stats(questions)
            print(f"Total: {stats['total']} question(s)")
            print("Categories:")
            for name, count in stats["categories"].items():
                print(f"  {name}: {count}")
            print("Difficulties:")
            for name, count in stats["difficulties"].items():
                print(f"  {name}: {count} ({POINTS[name]} pt each)")
            return 0

        # play
        count = getattr(args, "count", None)
        rng = random.Random(getattr(args, "seed", None))
        selected = select_questions(
            questions,
            category=getattr(args, "category", None),
            difficulty=getattr(args, "difficulty", None),
            count=count,
            shuffle=not getattr(args, "no_shuffle", False),
            rng=rng,
        )
        time_limit = getattr(args, "time_limit", None)
        if time_limit is not None and time_limit <= 0:
            raise QuizError("time limit must be positive")
        print(f"Quiz: {len(selected)} question(s). Good luck!")
        result = run_quiz(
            selected,
            time_limit=time_limit,
            shuffle_choices_flag=not getattr(args, "no_shuffle", False),
            rng=rng,
        )
        print("\n--- Result ---")
        for line in result.summary_lines():
            print(line)
        if result.records and not getattr(args, "no_save", False):
            save_history(args.history, result.to_history_entry())
            print(f"Saved to {args.history}")
        return 0
    except QuizError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
