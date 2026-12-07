import ast
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, pipeline, projection


class PlainQuestionReleaseGapTests(unittest.TestCase):
    def _formalization(self, question):
        return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]

    def test_seeded_integer_decimal_fraction_and_negative_claims_have_false_safe_words(self):
        rng = random.Random(20261205)
        cases = []
        for _ in range(8):
            left = rng.randint(-30, 30)
            right = rng.randint(-30, 30)
            total = left + right
            cases.extend([
                (f"What is {left} + {right} = {total}?", Fraction(total)),
                (f"What is {left} + {right} = {total + 1}?", Fraction(total)),
            ])
        for _ in range(6):
            left = f"{rng.randint(-9, 9)}.{rng.randint(1, 9)}"
            right = f"{rng.randint(-9, 9)}.{rng.randint(1, 9)}"
            total = Fraction(left) + Fraction(right)
            cases.append((f"What is {left} + {right} = {total.numerator}/{total.denominator}?", total))
        for _ in range(6):
            left_num, left_den = rng.randint(1, 9), rng.randint(2, 9)
            right_num, right_den = rng.randint(1, 9), rng.randint(2, 9)
            total = Fraction(left_num, left_den) + Fraction(right_num, right_den)
            cases.append((
                f"What is -{left_num}/{left_den} + {right_num}/{right_den} = {-Fraction(left_num, left_den) + Fraction(right_num, right_den)}?",
                -Fraction(left_num, left_den) + Fraction(right_num, right_den),
            ))
        for index, (question, independent_value) in enumerate(cases):
            with self.subTest(index=index, question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                answer = formalization["plain_answer"]
                self.assertIn(receipt["verdict"], {"ARITHMETIC_TRUE", "ARITHMETIC_FALSE"})
                self.assertEqual(Fraction(receipt["left"]), independent_value)
                self.assertLessEqual(answer.count("="), 1)
                if receipt["verdict"] == "ARITHMETIC_FALSE":
                    self.assertTrue(answer.startswith("False"), answer)
                    self.assertIn(str(independent_value), answer)
                else:
                    self.assertTrue(answer.startswith("True"), answer)

    @staticmethod
    def _fraction_expression(text):
        tree = ast.parse(text.replace("×", "*").replace(",", ""), mode="eval")

        def visit(node):
            if isinstance(node, ast.Expression):
                return visit(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                return Fraction(str(node.value))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                value = visit(node.operand)
                return value if isinstance(node.op, ast.UAdd) else -value
            if isinstance(node, ast.BinOp):
                left, right = visit(node.left), visit(node.right)
                if isinstance(node.op, ast.Add):
                    return left + right
                if isinstance(node.op, ast.Sub):
                    return left - right
                if isinstance(node.op, ast.Mult):
                    return left * right
                if isinstance(node.op, ast.Div):
                    return left / right
            raise AssertionError(f"unsupported printed expression: {text!r}")

        return visit(tree)

    def test_all_supported_operator_spellings_build_answers_from_receipts(self):
        # These are the spellings accepted by the front door.  The four
        # question forms ensure the sentence builder never falls back to
        # reparsing the caller's prose.
        cases = [
            ("6", "+", "3", "9", "10"),
            ("0.5", "plus", "0.25", "3/4", "1"),
            ("-6", "-", "3", "-9", "-8"),
            ("-6", "minus", "3", "-9", "-8"),
            ("1,000", "*", "2", "2000", "2001"),
            ("6", "x", "3", "18", "19"),
            ("1/2", "×", "2", "1", "2"),
            ("6", "times", "3", "18", "19"),
            ("1", "/", "4", "1/4", "3"),
            ("1/2", "divided by", "1/4", "2", "3"),
        ]
        forms = (
            "What is {a} {op} {b} = {c}?",
            "Is {a} {op} {b} = {c}?",
            "{a} {op} {b} = {c}",
            "What is {a} {op} {b} equal to {c}?",
        )
        for a, op, b, true_value, false_value in cases:
            normalized_op = (op.replace("plus", "+").replace("minus", "-")
                             .replace("times", "*").replace("divided by", "/")
                             .replace("x", "*").replace("×", "*"))
            left_value, right_value = Fraction(a.replace(",", "")), Fraction(b.replace(",", ""))
            if normalized_op == "+":
                expected_left = left_value + right_value
            elif normalized_op == "-":
                expected_left = left_value - right_value
            elif normalized_op == "*":
                expected_left = left_value * right_value
            else:
                expected_left = left_value / right_value
            for form in forms:
                for claimed, should_be_true in ((true_value, True), (false_value, False)):
                    question = form.format(a=a, op=op, b=b, c=claimed)
                    with self.subTest(question=question):
                        formalization = self._formalization(question)
                        receipt = formalization.get("native_receipt")
                        answer = formalization.get("plain_answer")
                        self.assertIsInstance(receipt, dict)
                        self.assertIsInstance(answer, str)
                        self.assertEqual(Fraction(receipt["left"]), expected_left)
                        self.assertEqual(answer.count("="), 1, answer)
                        prefix, body = answer.split(" — ", 1)
                        self.assertEqual(prefix, "True" if should_be_true else "False")
                        rendered_left, rendered_value = body.split(" = ", 1)
                        computed_text = rendered_value.split(", not ", 1)[0]
                        self.assertEqual(self._fraction_expression(rendered_left), expected_left)
                        self.assertEqual(Fraction(computed_text), expected_left)
                        if should_be_true:
                            self.assertNotIn(", not ", body)
                            self.assertEqual(Fraction(claimed), expected_left)
                        else:
                            self.assertIn(f", not {claimed}", body)

    def test_plain_question_catches_raw_front_door_refusals(self):
        for question in ("", "   ", "x" * 5000, "Calculate 64 20*9 6283?"):
            with self.subTest(question=question[:20]):
                result = fraction_server.mathcase_plain_question(question)
                data = result["data"]
                self.assertEqual(data["schema"], "mathcase-plain-question-v1")
                self.assertIsInstance(data["answer_sentence"], str)
                self.assertTrue(data["answer_sentence"])
                self.assertIsInstance(data["how_worked"], list)
                self.assertIsInstance(data["questions"], list)
                self.assertGreaterEqual(len(data["questions"]), 1)
                self.assertIsNone(data["receipt"])

    def test_value_and_equality_questions_agree_on_left_associative_operator_chains(self):
        """A claim must use the same left-to-right expression as its value question."""
        operands_by_style = (
            (["64", "8", "4", "2", "1"], True),
            (["6.0", "2", "1.5", "2", "1"], True),
            (["1/2", "2", "4", "2", "1"], True),
            (["1,000", "2", "5", "2", "1"], True),
        )
        # These are the symbol spellings accepted for arbitrary expression
        # chains.  Word spellings remain covered by the two-operand matrix
        # above because the front door intentionally keeps those patterns
        # conservative.
        operators = ("+", "-", "*", "x", "×", "/")
        for operands, allow_unspaced in operands_by_style:
            for operator in operators:
                for length in (3, 4, 5):
                    selected = operands[:length]
                    spacings = (False, True) if allow_unspaced else (True,)
                    if operator in {"x", "×"}:
                        spacings = (True,)
                    for spaced in spacings:
                        separator = f" {operator} " if spaced else operator
                        expression = separator.join(selected)
                        expected = self._fraction_expression(
                            expression.replace("x", "*").replace("×", "*").replace(",", "")
                        )
                        true_question = f"What is {expression}?"
                        claim_question = f"Is {expression} = {expected}?"
                        false_value = expected + 1
                        false_question = f"Is {expression} = {false_value}?"
                        with self.subTest(expression=expression):
                            value_form = self._formalization(true_question)
                            true_form = self._formalization(claim_question)
                            false_form = self._formalization(false_question)
                            for form in (value_form, true_form, false_form):
                                receipt = form.get("native_receipt")
                                self.assertIsInstance(receipt, dict)
                                self.assertEqual(Fraction(receipt["left"]), expected)
                            self.assertEqual(
                                true_form["native_receipt"]["verdict"], "ARITHMETIC_TRUE"
                            )
                            self.assertEqual(
                                false_form["native_receipt"]["verdict"], "ARITHMETIC_FALSE"
                            )
                            self.assertEqual(
                                self._fraction_expression(value_form["plain_answer"].split(" = ", 1)[0]),
                                expected,
                            )

    def test_junk_and_unsupported_spacing_return_plain_question_shape(self):
        for question in ("What is 1 000 + 1?", "What is 1/0?", "This is not a supported route"):
            with self.subTest(question=question):
                result = fraction_server.mathcase_plain_question(question)
                data = result["data"]
                self.assertEqual(data["schema"], "mathcase-plain-question-v1")
                self.assertIsInstance(data["answer_sentence"], str)
                self.assertIsInstance(data["how_worked"], list)
                self.assertIsInstance(data["questions"], list)
                self.assertIsNone(data["receipt"])

    def test_v2_geometry_receipts_replay_through_catalog_and_guided_link(self):
        receipt = catalog.check_case(
            "bounded-concrete-math",
            {"operation": "rectangle_area", "arguments": {"width": "5", "height": "3"}, "expected": None},
        )["data"]["receipt"]
        self.assertEqual(receipt["schema"], "mathcase-bounded-concrete-math-v2")
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        from mathcase.connect import guided_loop
        linked = guided_loop._link_receipts([receipt], field="receipts")
        self.assertEqual(linked[0]["case_id"], "bounded-concrete-math")
        self.assertEqual(linked[0]["verdict"], "CONCRETE_COMPUTED")
        altered = dict(receipt)
        altered["receipt_sha256"] = "0" * 64
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(altered)

    def test_zero_power_plain_question_explains_convention(self):
        answer = self._formalization("What is 0^0?")["plain_answer"]
        self.assertEqual(answer, "0^0 = 1 by convention")

    def test_calculus_domain_refusal_preserves_typed_input(self):
        result = fraction_server.mathcase_check_math("derivative", "1 + 0*ln(pi - 4)", "0")
        self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED")
        self.assertIn("pi - 4", result["why"])
        self.assertNotIn("-4 + pi", result["why"])

    def test_calculus_division_refusal_preserves_typed_denominator(self):
        result = fraction_server.mathcase_check_math("derivative", "1 + 0*(1/(e - e))", "0")
        self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED")
        self.assertIn("e - e", result["why"])
        self.assertNotIn("-1 * e + e", result["why"])


if __name__ == "__main__":
    unittest.main()
