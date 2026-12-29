"""Tests for quiz.py. Run with: python3 -m unittest -v"""

import json
import random
import tempfile
import unittest
from pathlib import Path

import quiz
from quiz import (
    Question,
    QuizError,
    QuizResult,
    AnswerRecord,
    bank_stats,
    load_history,
    load_questions,
    main,
    run_quiz,
    save_history,
    select_questions,
    shuffled_choices,
    validate_question,
)

BANK = Path(__file__).with_name("questions.json")


def make_question(**overrides):
    data = {
        "question": "2 + 2?",
        "choices": ["3", "4", "5"],
        "answer": 1,
        "category": "math",
        "difficulty": "easy",
    }
    data.update(overrides)
    return validate_question(data, 1)


class ValidateQuestionTests(unittest.TestCase):
    def test_valid_question(self):
        q = make_question()
        self.assertEqual(q.correct_choice, "4")
        self.assertEqual(q.points, 1)

    def test_points_by_difficulty(self):
        self.assertEqual(make_question(difficulty="medium").points, 2)
        self.assertEqual(make_question(difficulty="hard").points, 3)

    def test_defaults(self):
        q = validate_question(
            {"question": "Q?", "choices": ["a", "b"], "answer": 0}, 1
        )
        self.assertEqual(q.category, "general")
        self.assertEqual(q.difficulty, "easy")

    def test_rejects_bad_entries(self):
        bad = [
            "not an object",
            {"choices": ["a", "b"], "answer": 0},
            {"question": "  ", "choices": ["a", "b"], "answer": 0},
            {"question": "Q?", "choices": ["only"], "answer": 0},
            {"question": "Q?", "choices": ["a", "a"], "answer": 0},
            {"question": "Q?", "choices": ["a", "b"], "answer": 2},
            {"question": "Q?", "choices": ["a", "b"], "answer": -1},
            {"question": "Q?", "choices": ["a", "b"], "answer": True},
            {"question": "Q?", "choices": ["a", "b"], "answer": 0,
             "difficulty": "impossible"},
        ]
        for entry in bad:
            with self.subTest(entry=entry):
                with self.assertRaises(QuizError):
                    validate_question(entry, 1)


class LoadQuestionsTests(unittest.TestCase):
    def test_bundled_bank_is_valid(self):
        questions = load_questions(BANK)
        self.assertGreaterEqual(len(questions), 10)
        stats = bank_stats(questions)
        self.assertEqual(stats["total"], len(questions))
        self.assertIn("python", stats["categories"])

    def test_missing_file(self):
        with self.assertRaises(QuizError):
            load_questions("/nonexistent/questions.json")

    def test_invalid_json_and_empty_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{nope", encoding="utf-8")
            with self.assertRaises(QuizError):
                load_questions(bad)
            empty = Path(tmp) / "empty.json"
            empty.write_text("[]", encoding="utf-8")
            with self.assertRaises(QuizError):
                load_questions(empty)

    def test_plain_list_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bank.json"
            path.write_text(
                json.dumps(
                    [{"question": "Q?", "choices": ["a", "b"], "answer": 1}]
                ),
                encoding="utf-8",
            )
            self.assertEqual(load_questions(path)[0].correct_choice, "b")


class SelectQuestionsTests(unittest.TestCase):
    def setUp(self):
        self.questions = [
            make_question(question="A?", category="math", difficulty="easy"),
            make_question(question="B?", category="math", difficulty="hard"),
            make_question(question="C?", category="science", difficulty="easy"),
        ]

    def test_filter_category_and_difficulty(self):
        picked = select_questions(
            self.questions, category="Math", shuffle=False
        )
        self.assertEqual([q.text for q in picked], ["A?", "B?"])
        picked = select_questions(
            self.questions, difficulty="hard", shuffle=False
        )
        self.assertEqual([q.text for q in picked], ["B?"])

    def test_count_caps_and_seed_is_reproducible(self):
        first = select_questions(
            self.questions, count=2, rng=random.Random(42)
        )
        second = select_questions(
            self.questions, count=2, rng=random.Random(42)
        )
        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)

    def test_no_match_and_bad_count(self):
        with self.assertRaises(QuizError):
            select_questions(self.questions, category="history")
        with self.assertRaises(QuizError):
            select_questions(self.questions, count=0)
        with self.assertRaises(QuizError):
            select_questions(self.questions, difficulty="impossible")


class ResultTests(unittest.TestCase):
    def record(self, correct, difficulty="easy", category="math",
               timed_out=False):
        q = make_question(difficulty=difficulty, category=category)
        return AnswerRecord(
            question=q,
            chosen=q.answer if correct else None,
            correct=correct,
            timed_out=timed_out,
            seconds=1.0,
        )

    def test_scoring_percentage_and_streak(self):
        result = QuizResult(records=[
            self.record(True),
            self.record(True, difficulty="hard"),
            self.record(False),
            self.record(True),
        ])
        self.assertEqual(result.correct_count, 3)
        self.assertEqual(result.score, 1 + 3 + 1)
        self.assertEqual(result.max_score, 1 + 3 + 1 + 1)
        self.assertEqual(result.percentage, 75.0)
        self.assertEqual(result.best_streak, 2)
        self.assertEqual(result.grade, "Great")

    def test_by_category_and_summary_review(self):
        result = QuizResult(records=[
            self.record(True, category="math"),
            self.record(False, category="science", timed_out=True),
        ])
        self.assertEqual(result.by_category(),
                         {"math": (1, 1), "science": (0, 1)})
        summary = "\n".join(result.summary_lines())
        self.assertIn("timed out", summary)
        self.assertIn("Correct answer: 4", summary)

    def test_empty_result(self):
        result = QuizResult()
        self.assertEqual(result.percentage, 0.0)
        self.assertEqual(result.total, 0)


class RunQuizTests(unittest.TestCase):
    def play(self, answers, questions=None, **kwargs):
        questions = questions or [make_question()]
        iterator = iter(answers)
        output = []
        result = run_quiz(
            questions,
            shuffle_choices_flag=False,
            input_fn=lambda prompt="": next(iterator),
            output_fn=output.append,
            **kwargs,
        )
        return result, "\n".join(output)

    def test_correct_and_wrong_answers(self):
        result, output = self.play(
            ["2", "1"],
            questions=[make_question(question="A?"),
                       make_question(question="B?")],
        )
        self.assertEqual(result.correct_count, 1)
        self.assertIn("Correct!", output)
        self.assertIn("Not quite", output)

    def test_invalid_input_reprompts(self):
        result, output = self.play(["x", "9", "2"])
        self.assertEqual(result.correct_count, 1)
        self.assertIn("Please enter a number", output)

    def test_quit_stops_early(self):
        result, _ = self.play(
            ["q"],
            questions=[make_question(), make_question()],
        )
        self.assertEqual(result.total, 0)

    def test_timeout_counts_wrong(self):
        ticks = iter([0.0, 100.0, 100.0])
        result, output = self.play(
            ["2"], time_limit=10, clock=lambda: next(ticks)
        )
        self.assertEqual(result.correct_count, 0)
        self.assertTrue(result.records[0].timed_out)
        self.assertIn("Time's up", output)

    def test_shuffled_choices_keep_correct_answer(self):
        q = make_question()
        displayed, index = shuffled_choices(q, random.Random(7))
        self.assertEqual(sorted(displayed), sorted(q.choices))
        self.assertEqual(displayed[index], q.correct_choice)


class HistoryTests(unittest.TestCase):
    def test_save_and_load_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.json"
            self.assertEqual(load_history(path), [])
            entry = QuizResult(records=[
                AnswerRecord(make_question(), 1, True, False, 1.0)
            ]).to_history_entry()
            save_history(path, entry)
            save_history(path, entry)
            history = load_history(path)
            self.assertEqual(len(history), 2)
            self.assertEqual(history[0]["percentage"], 100.0)

    def test_corrupt_history_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.json"
            path.write_text("not json", encoding="utf-8")
            with self.assertRaises(QuizError):
                load_history(path)


class CliTests(unittest.TestCase):
    def test_validate_and_categories(self):
        self.assertEqual(main(["--bank", str(BANK), "validate"]), 0)
        self.assertEqual(main(["--bank", str(BANK), "categories"]), 0)

    def test_missing_bank_returns_error(self):
        self.assertEqual(
            main(["--bank", "/nonexistent/bank.json", "validate"]), 1
        )


if __name__ == "__main__":
    unittest.main()
