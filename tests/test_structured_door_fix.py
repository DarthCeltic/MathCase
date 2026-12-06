import json
import random
import unittest

from mathcase.connect import fraction_server, pipeline


def _data(kind, problem, answer):
    result = fraction_server.mathcase_check_math(kind, problem, answer)
    if "data" not in result:
        raise AssertionError(result)
    return result["data"]


class StructuredDoorFixTests(unittest.TestCase):
    def test_number_theory_sentences_are_fact_based(self):
        false_claim = _data("divisibility", "5|42", "true")
        self.assertIn("does not divide", false_claim["answer_sentence"])
        self.assertNotIn("True — 5 divides 42", false_claim["answer_sentence"])
        true_fact = _data("divisibility", "6|42", "false")
        self.assertIn("6 divides 42", true_fact["answer_sentence"])
        self.assertIn("remainder 0", true_fact["answer_sentence"])

    def test_domains_and_exact_forms(self):
        for value in ("0", "1", "-7"):
            refusal = fraction_server.mathcase_check_math("primality", value, "composite")
            self.assertEqual(refusal["code"], "NUMBER_PRIMALITY_DOMAIN")
        self.assertEqual(_data("base_conversion", "value=101; from=2; to=10", "5")["verdict"], "NUMBER_TRUE")
        self.assertEqual(fraction_server.mathcase_check_math("base_conversion", "value=19; from=2; to=10", "5")["code"], "NUMBER_BASE_INVALID")
        identity = _data("power_identity", json.dumps({"base": "2", "left_exponent": 3, "right_exponent": 4, "operator": "+"}), "true")
        self.assertEqual(identity["answer_sentence"], "True — 2^3 * 2^4 = 2^7")
        self.assertEqual(_data("ratio_simplify", json.dumps({"left": 12, "right": 18}), "4:6")["verdict"], "RATIO_FALSE")
        self.assertEqual(fraction_server.mathcase_check_math("percent_change", json.dumps({"old": 100, "new": 125}), "25")["code"], "RATIO_INPUT_INVALID")
        inverse = _data("modular_inverse", "3 mod 7", "5")
        self.assertIn("3 × 5", inverse["answer_sentence"])
        self.assertIn("indexing starts at 0", _data("sequence_term", "type=arithmetic; first=3; difference=2; index=4", "11")["answer_sentence"])

    def test_algebra_calculus_and_exact_geometry_expansions(self):
        self.assertEqual(_data("roots", "x^2 - 5*x + 6 = 0", "2,3")["verdict"], "ALGEBRA_TRUE")
        for problem, answer in (
            ("1/x", "-1/x^2"),
            ("(x+1)/(x-1)", "-2/(x-1)^2"),
            ("sin(x)*cos(x)", "cos(x)^2 - sin(x)^2"),
            ("ln(x^2)", "2/x"),
            ("exp(2*x)", "2*exp(2*x)"),
        ):
            self.assertEqual(_data("derivative", problem, answer)["verdict"], "CALCULUS_TRUE")
        self.assertEqual(_data("limit", "(x^2-1)/(x-1); at=1", "2")["verdict"], "CALCULUS_TRUE")
        self.assertEqual(_data("antiderivative", "cos(x)", "sin(x)")["verdict"], "CALCULUS_TRUE")
        self.assertEqual(_data("factorial", "20", "2432902008176640000")["verdict"], "NUMBER_TRUE")
        self.assertEqual(_data("pythagoras", json.dumps({"a": "2", "b": "2"}), "2*sqrt(2)")["verdict"], "GEOMETRY_TRUE")
        self.assertEqual(_data("circle_area", json.dumps({"radius": "1/2"}), "pi/4")["verdict"], "GEOMETRY_TRUE")
        self.assertEqual(_data("log", json.dumps({"base": "4", "argument": "2"}), "1/2")["verdict"], "EXPONENT_TRUE")

    def test_independent_unit_table_round_trips(self):
        table = {
            ("inch", "foot"): "1/12", ("foot", "inch"): "12",
            ("mile", "foot"): "5280", ("foot", "mile"): "1/5280",
            ("mile", "meter"): "1609.344", ("meter", "mile"): "125/201168",
            ("inch", "meter"): "0.0254", ("meter", "inch"): "5000/127",
            ("foot", "meter"): "0.3048", ("meter", "foot"): "1250/381",
        }
        for (source, target), expected in table.items():
            result = _data("unit_conversion", json.dumps({"value": "1", "from": source, "to": target}), expected)
            self.assertEqual(result["verdict"], "GEOMETRY_TRUE", (source, target))

    def test_generated_base_conversions_cover_source_and_target_domain(self):
        alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        def written(value: int, base: int) -> str:
            if value == 0:
                return "0"
            digits = []
            while value:
                value, remainder = divmod(value, base)
                digits.append(alphabet[remainder])
            return "".join(reversed(digits))

        rng = random.Random(20261206)
        for _ in range(200):
            source = rng.randint(2, 36)
            target = rng.randint(2, 36)
            value = rng.randint(0, 1_000_000)
            problem = f"value={written(value, source)}; from={source}; to={target}"
            expected = written(value, target)
            result = _data("base_conversion", problem, expected)
            self.assertEqual(result["verdict"], "NUMBER_TRUE")
            wrong = expected + ("0" if expected != "0" else "1")
            self.assertEqual(_data("base_conversion", problem, wrong)["verdict"], "NUMBER_FALSE")

    def test_plain_and_structured_doors_agree_on_overlap(self):
        cases = (
            ("Convert 5 miles to kilometers", "unit_conversion", '{"value":"5","from":"mile","to":"kilometer"}', "25146/3125", "25146/3125", {"numerator": "25146", "denominator": "3125"}),
            ("How many ways can I choose 3 people from 10?", "choose", "n=10; k=3", "120", 120, 120),
            ("What is the gcd of 84 and 126?", "gcd", "84,126", "42", 42, 42),
            ("Is 97 a prime number?", "primality", "97", "prime", "prime", True),
            ("What is the area of a rectangle with width 6 and height 9?", "rectangle_area", '{"width":"6","height":"9"}', "54", "54", {"numerator": "54", "denominator": "1"}),
            ("What is the area of a circle with radius 3?", "circle_area", '{"radius":"3"}', "9*pi", "9*pi", {"coefficient": {"numerator": "9", "denominator": "1"}, "symbol": "pi"}),
            ("What is the unit rate for 18 dollars in 4 boxes?", "unit_rate", '{"total":"18","count":"4","total_unit":"dollars","count_unit":"boxes"}', "9/2", "9/2", {"numerator": "9", "denominator": "2"}),
        )
        for question, kind, problem, answer, structured_expected, plain_expected in cases:
            with self.subTest(question=question):
                plain = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]["native_receipt"]
                structured = fraction_server.mathcase_check_math(kind, problem, answer)["data"]["receipt"]
                if "computed" in structured:
                    self.assertEqual(structured["computed"], structured_expected)
                else:
                    self.assertEqual(structured["result"]["expected"], structured_expected)
                self.assertEqual(plain["result"], plain_expected)
                self.assertEqual(plain["verdict"], "CONCRETE_COMPUTED")

    def test_true_and_false_sentences_state_the_checked_fact(self):
        cases = (
            ("divisibility", "6|42", "true", "false", "6 divides 42"),
            ("primality", "97", "prime", "composite", "97 is prime"),
            ("base_conversion", "value=101; from=2; to=10", "5", "6", "101 in base 2 is 5 in base 10"),
            ("power_identity", json.dumps({"base":"2","left_exponent":3,"right_exponent":4,"operator":"+"}), "true", "false", "2^3 * 2^4 = 2^7"),
            ("ratio_simplify", '{"left":12,"right":18}', "2:3", "4:6", "simplest form"),
            ("modular_inverse", "3 mod 7", "5", "4", "least non-negative inverse"),
            ("sequence_term", "type=arithmetic; first=3; difference=2; index=4", "11", "12", "indexing starts at 0"),
            ("factorial", "20", "2432902008176640000", "1", "20! = 2432902008176640000"),
        )
        for kind, problem, answer, wrong, fact in cases:
            with self.subTest(kind=kind):
                true_text = _data(kind, problem, answer)["answer_sentence"]
                false_text = _data(kind, problem, wrong)["answer_sentence"]
                self.assertIn(fact, true_text)
                if kind == "power_identity":
                    self.assertIn("identity holds", false_text)
                else:
                    self.assertIn(fact, false_text)

    def test_round_two_sentence_shapes_name_the_values(self):
        self.assertIn("12:18 in simplest form is 2:3", _data("ratio_simplify", '{"left":12,"right":18}', "2:3")["answer_sentence"])
        self.assertIn("change from 80 to 100 is 25%", _data("percent_change", '{"old":80,"new":100}', "25%")["answer_sentence"])
        identity_false = _data("power_identity", '{"base":"3","left_exponent":2,"right_exponent":5,"operator":"*"}', "false")["answer_sentence"]
        self.assertIn("identity holds", identity_false)
        eigen = _data("eigenpair", "[[2,0],[0,3]]", '{"value":2,"vector":[1,1]}')["answer_sentence"]
        self.assertIn("A v = [2,3]", eigen)
        self.assertIn("2 × v = [2,2]", eigen)
        linear = _data("linear_systems", '{"matrix":[[1,1],[1,-1]],"rhs":[4,2],"variables":["x","y"]}', '{"x":"3","y":"1"}')
        self.assertIn("x = 3, y = 1", linear["answer_sentence"])
        midpoint = _data("midpoint", '{"x1":0,"y1":0,"x2":2,"y2":-2}', '["1","-1"]')
        self.assertIn("(1, -1)", midpoint["answer_sentence"])
        self.assertIn("π", _data("circle_area", '{"radius":"1"}', "1*pi")["answer_sentence"])
        self.assertIn("(9/4)π", _data("circle_area", '{"radius":"3/2"}', "9/4*pi")["answer_sentence"])
        complex_answer = _data(
            "complex_subtract",
            '{"left":{"real":"3","imag":"-2"},"right":{"real":"0","imag":"-1"}}',
            '{"real":"3","imag":"-1"}',
        )
        self.assertIn("3 - i", complex_answer["answer_sentence"])

    def test_structured_door_never_exposes_python_exception_text(self):
        cases = (
            ("antiderivative", "exp(x)", "exp(x)"),
            ("antiderivative", "1/x", "ln(x)"),
            ("antiderivative", "2*x*cos(x^2)", "sin(x^2)"),
            ("antiderivative", "1/x^2", "-1/x"),
            ("pythagoras", '{"a":"1/2","b":"1/2"}', "1/2*sqrt(2)"),
        )
        for kind, problem, answer in cases:
            with self.subTest(kind=kind):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                text = json.dumps(result, ensure_ascii=False)
                self.assertNotIn("Traceback", text)
                self.assertNotIn("NoneType", text)
                self.assertNotIn("tuple index out of range", text)


if __name__ == "__main__":
    unittest.main()
