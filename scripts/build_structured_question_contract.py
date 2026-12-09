"""Build the checked structured-question contract from explicit test vectors."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "config" / "structured_question_contract.json"


def t(kind: str, problem: str, answer: str, verdict: str) -> dict:
    return {"kind": kind, "problem": problem, "answer": answer, "expected": {"verdict": verdict}}


def r(kind: str, problem: str, answer: str, code: str) -> dict:
    return {"kind": kind, "problem": problem, "answer": answer, "expected": {"code": code}}


SPECS = [
    t("evaluate", "2+2", "4", "STRUCTURED_TRUE"), t("evaluate", "2+2", "5", "STRUCTURED_FALSE"),
    t("identity", "x^2+2*x+1", "(x+1)^2", "STRUCTURED_TRUE"), t("identity", "x^2", "x^2+1", "STRUCTURED_FALSE"),
    t("simplify", "(x+1)^2", "x^2+2*x+1", "STRUCTURED_TRUE"),
    t("roots", "x^2 - 5*x + 6", "2, 3", "ALGEBRA_TRUE"), t("roots", "x^2 - 5*x + 6", "2, 4", "ALGEBRA_FALSE"),
    t("factorization", "x^2 - 5*x + 6", "(x - 2)*(x - 3)", "ALGEBRA_TRUE"),
    t("linear_system", "x+y=5; x-y=1", "x=3; y=2", "ALGEBRA_TRUE"),
    t("linear_system", '{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}', '{"x":"2","y":"1"}', "LINEAR_SYSTEM_TRUE"),
    t("linear_system", '{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}', '{"x":"3","y":"1"}', "LINEAR_SYSTEM_FALSE"),
    t("linear_system", '{"A":[[2,0],[0,3]],"b":[4,9]}', "[2,3]", "MATRIX_TRUE"),
    t("linear_system", '{"A":[[2,0],[0,3]],"b":[4,9]}', "[2,4]", "MATRIX_FALSE"),
    t("inequality", "2*x+3 < 11", "x < 4", "ALGEBRA_TRUE"),
    t("gcd", "84,30", "6", "NUMBER_TRUE"), t("gcd", "84,30", "7", "NUMBER_FALSE"),
    t("lcm", "4,6", "12", "NUMBER_TRUE"), t("lcm", "4,6", "10", "NUMBER_FALSE"),
    t("modular", "14 mod 5", "4", "NUMBER_TRUE"), t("modular", "14 mod 5", "3", "NUMBER_FALSE"),
    t("modular_inverse", "3 mod 7", "5", "NUMBER_TRUE"), t("modular_inverse", "3 mod 7", "4", "NUMBER_FALSE"),
    t("congruences", "x ≡ 2 (mod 3); x ≡ 3 (mod 5)", "8", "NUMBER_TRUE"),
    t("congruences", "x ≡ 2 (mod 3); x ≡ 3 (mod 5)", "7", "NUMBER_FALSE"),
    t("divisibility", "6|42", "true", "NUMBER_TRUE"), t("divisibility", "6|42", "false", "NUMBER_FALSE"),
    t("primality", "97", "prime", "NUMBER_TRUE"), t("primality", "97", "composite", "NUMBER_FALSE"),
    t("integer_factorization", "360", "2^3 * 3^2 * 5", "NUMBER_TRUE"),
    t("integer_factorization", "360", "2^2 * 3^2 * 5", "NUMBER_FALSE"),
    t("base_conversion", "value=255; from=10; to=16", "FF", "NUMBER_TRUE"),
    t("base_conversion", "value=255; from=10; to=16", "FE", "NUMBER_FALSE"),
    t("factorial", "5", "120", "NUMBER_TRUE"), t("factorial", "5", "121", "NUMBER_FALSE"),
    t("choose", "n=8; k=3", "56", "NUMBER_TRUE"), t("choose", "n=8; k=3", "55", "NUMBER_FALSE"),
    t("permutations", "n=5; k=2", "20", "NUMBER_TRUE"), t("permutations", "n=5; k=2", "21", "NUMBER_FALSE"),
    t("sequence_sum", "type=arithmetic; first=1; difference=2; terms=5", "25", "NUMBER_TRUE"),
    t("sequence_sum", "type=arithmetic; first=1; difference=2; terms=5", "26", "NUMBER_FALSE"),
    t("sequence_term", "type=geometric; first=3; ratio=2; index=4", "48", "NUMBER_TRUE"),
    t("sequence_term", "type=geometric; first=3; ratio=2; index=4", "49", "NUMBER_FALSE"),
    t("recurrence_term", "first=2; multiplier=3; increment=1; index=4", "202", "SEQUENCE_TRUE"),
    t("recurrence_term", "first=2; multiplier=3; increment=1; index=4", "203", "SEQUENCE_FALSE"),
    t("recurrence_sum", "first=1; multiplier=2; increment=0; terms=5", "31", "SEQUENCE_TRUE"),
    t("recurrence_sum", "first=1; multiplier=2; increment=0; terms=5", "32", "SEQUENCE_FALSE"),
    t("derivative", "x^3 + 2*x", "3*x^2 + 2", "CALCULUS_TRUE"),
    t("derivative", "x^3 + 2*x", "3*x^2 + 1", "CALCULUS_FALSE"),
    t("antiderivative", "3*x^2 + 2", "x^3 + 2*x", "CALCULUS_TRUE"),
    t("antiderivative", "3*x^2 + 2", "x^3 + x", "CALCULUS_FALSE"),
    t("definite_integral", "x^2; a=0; b=3", "9", "CALCULUS_TRUE"),
    t("definite_integral", "x^2; a=0; b=3", "8", "CALCULUS_FALSE"),
    t("limit", "(x^2 - 1)/(x - 1); at=2", "3", "CALCULUS_TRUE"),
    t("limit", "(x^2 - 1)/(x - 1); at=2", "4", "CALCULUS_FALSE"),
    t("tangent_line", "x^2; at=2", "4*x - 4", "CALCULUS_TRUE"),
    t("tangent_line", "x^2; at=2", "4*x - 3", "CALCULUS_FALSE"),
    t("matrix_sum", '{"A":[[1,2],[3,4]],"B":[[5,6],[7,8]]}', "[[6,8],[10,12]]", "MATRIX_TRUE"),
    t("matrix_sum", '{"A":[[1,2],[3,4]],"B":[[5,6],[7,8]]}', "[[6,8],[10,13]]", "MATRIX_FALSE"),
    t("matrix_product", '{"A":[[1,2],[3,4]],"B":[[2,0],[1,2]]}', "[[4,4],[10,8]]", "MATRIX_TRUE"),
    t("matrix_product", '{"A":[[1,2],[3,4]],"B":[[2,0],[1,2]]}', "[[4,4],[10,9]]", "MATRIX_FALSE"),
    t("determinant", "[[1,2],[3,4]]", "-2", "MATRIX_TRUE"), t("determinant", "[[1,2],[3,4]]", "-1", "MATRIX_FALSE"),
    t("matrix_inverse", "[[1,2],[3,4]]", "[[-2,1],[\"3/2\",\"-1/2\"]]", "MATRIX_TRUE"),
    t("matrix_inverse", "[[1,2],[3,4]]", "[[-2,1],[\"3/2\",\"1/2\"]]", "MATRIX_FALSE"),
    t("linear_solve", '{"A":[[2,0],[0,3]],"b":[4,9]}', "[2,3]", "MATRIX_TRUE"),
    t("linear_solve", '{"A":[[2,0],[0,3]],"b":[4,9]}', "[2,4]", "MATRIX_FALSE"),
    t("matrix_rank", "[[1,2],[2,4]]", "1", "MATRIX_TRUE"), t("matrix_rank", "[[1,2],[2,4]]", "2", "MATRIX_FALSE"),
    t("eigenpair", "[[2,0],[0,3]]", '{"value":2,"vector":[1,0]}', "MATRIX_TRUE"),
    t("eigenpair", "[[2,0],[0,3]]", '{"value":3,"vector":[1,0]}', "MATRIX_FALSE"),
    t("mean", "[1,2,4]", "7/3", "STATISTICS_TRUE"), t("mean", "[1,2,4]", "3", "STATISTICS_FALSE"),
    t("median", "[1,2,4,8]", "3", "STATISTICS_TRUE"), t("median", "[1,2,4,8]", "4", "STATISTICS_FALSE"),
    t("mode", "[1,2,2,3]", "[2]", "STATISTICS_TRUE"), t("mode", "[1,2,2,3]", "[1]", "STATISTICS_FALSE"),
    t("range", "[-2,1,5]", "7", "STATISTICS_TRUE"), t("range", "[-2,1,5]", "8", "STATISTICS_FALSE"),
    t("variance", "[1,2,3]", "2/3", "STATISTICS_TRUE"), t("variance", "[1,2,3]", "1", "STATISTICS_FALSE"),
    t("sample_variance", "[2,4,4,4,5,5,7,9]", "32/7", "STATISTICS_TRUE"), t("sample_variance", "[2,4,4,4,5,5,7,9]", "4", "STATISTICS_FALSE"),
    t("standard_deviation", "[2,4,4,4,5,5,7,9]", "2", "STATISTICS_TRUE"), t("sample_standard_deviation", "[2,4,4,4,5,5,7,9]", "sqrt(32/7)", "STATISTICS_TRUE"),
    t("iqr", "[1,3,5,7,9,11]", "6", "STATISTICS_TRUE"), t("quartiles", "[1,3,5,7,9,11]", '["3","6","9"]', "STATISTICS_TRUE"),
    t("five_number_summary", "[1,3,5,7,9]", '["1","2","5","8","9"]', "STATISTICS_TRUE"),
    t("outliers", "[1,2,3,4,40]", "[]", "STATISTICS_TRUE"), t("outliers", "[1,2,3,4,5,6,100]", '["100"]', "STATISTICS_TRUE"),
    t("z_score", '{"x":85,"mean":70,"sd":10}', "3/2", "STATISTICS_TRUE"),
    t("binomial_probability", '{"n":3,"k":2,"p":"1/2"}', "3/8", "STATISTICS_TRUE"),
    t("binomial_probability", '{"n":3,"k":2,"p":"1/2"}', "1/2", "STATISTICS_FALSE"),
    t("circle_area", '{"radius":3}', "9*pi", "GEOMETRY_TRUE"), t("circle_circumference", '{"radius":"3/2"}', "3*pi", "GEOMETRY_TRUE"),
    t("rectangle_area", '{"width":6,"height":9}', "54", "GEOMETRY_TRUE"), t("rectangle_perimeter", '{"width":6,"height":9}', "30", "GEOMETRY_TRUE"),
    t("triangle_area", '{"base":6,"height":4}', "12", "GEOMETRY_TRUE"), t("cube_volume", '{"side":3}', "27", "GEOMETRY_TRUE"),
    t("pythagoras", '{"a":3,"b":4}', "5", "GEOMETRY_TRUE"), t("distance", '{"x1":0,"y1":0,"x2":3,"y2":4}', "5", "GEOMETRY_TRUE"),
    t("slope", '{"x1":0,"y1":1,"x2":2,"y2":5}', "2", "GEOMETRY_TRUE"), t("midpoint", '{"x1":0,"y1":0,"x2":4,"y2":6}', "[2,3]", "GEOMETRY_TRUE"),
    t("line_through_points", '{"x1":0,"y1":1,"x2":2,"y2":5}', '{"slope":2,"intercept":1}', "GEOMETRY_TRUE"),
    t("unit_conversion", '{"value":12,"from":"miles","to":"kilometers"}', "301752/15625", "GEOMETRY_TRUE"),
    t("ratio_simplify", '{"left":12,"right":18}', "2:3", "RATIO_TRUE"), t("ratio_equal", '{"left":"2:3","right":"4:6"}', "true", "RATIO_TRUE"),
    t("proportion", '{"a":2,"b":3,"c":4}', "6", "RATIO_TRUE"), t("unit_rate", '{"total":18,"count":4,"total_unit":"dollars","count_unit":"boxes"}', "9/2", "RATIO_TRUE"),
    t("percent_change", '{"old":100,"new":125}', "25%", "RATIO_TRUE"), t("simple_interest", '{"principal":1000,"rate":"5%","periods":2}', "100", "RATIO_TRUE"),
    t("linear_systems", '{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}', '{"x":"2","y":"1"}', "LINEAR_SYSTEM_TRUE"),
    t("linear_systems", '{"matrix":[[2,1],[1,-1]],"rhs":[5,1],"variables":["x","y"]}', '{"x":"3","y":"1"}', "LINEAR_SYSTEM_FALSE"),
    t("power", '{"base":"2","exponent":10}', "1024", "EXPONENT_TRUE"), t("root", '{"radicand":"144","index":2}', "12", "EXPONENT_TRUE"),
    t("log", '{"base":"2","argument":"8"}', "3", "EXPONENT_TRUE"), t("power_identity", '{"base":2,"left_exponent":3,"right_exponent":5,"operator":"+"}', "true", "EXPONENT_TRUE"),
    t("sin", '{"angle":"30","unit":"degrees"}', "1/2", "TRIG_TRUE"), t("cos", '{"angle":"60","unit":"degrees"}', "1/2", "TRIG_TRUE"), t("tan", '{"angle":"45","unit":"degrees"}', "1", "TRIG_TRUE"),
    t("complex_add", '{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', '{"real":"4","imag":"1"}', "COMPLEX_TRUE"),
    t("complex_subtract", '{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', '{"real":"-2","imag":"3"}', "COMPLEX_TRUE"),
    t("complex_multiply", '{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', '{"real":"5","imag":"5"}', "COMPLEX_TRUE"),
    t("complex_divide", '{"left":{"real":"1","imag":"2"},"right":{"real":"3","imag":"-1"}}', '{"real":"1/10","imag":"7/10"}', "COMPLEX_TRUE"),
    t("complex_conjugate", '{"value":{"real":"1/2","imag":"-3/4"}}', '{"real":"1/2","imag":"3/4"}', "COMPLEX_TRUE"),
    t("complex_modulus_squared", '{"value":{"real":"3","imag":"4"}}', "25", "COMPLEX_TRUE"),
    t("finite_claim", "n in range(0, 40)", "(n*n + n + 41) % 2 == 1", "FINITE_TRUE"),
    t("finite_claim", "n in range(0, 41)", "len([d for d in range(1, n*n + n + 42) if (n*n + n + 41) % d == 0]) == 2", "FINITE_FALSE"),
    r("finite_claim", "x in range(0, 1000); y in range(0, 1000)", "x + y >= 0", "FINITE_DOMAIN_TOO_LARGE"),
    r("finite_claim", "n in range(5)", "n / 2 == 1", "FINITE_UNSUPPORTED"),
    r("evaluate", "1/0", "0", "STRUCTURED_DIVISION_BY_ZERO"),
    r("inequality", "x^2 < 4", "x < 2", "ALGEBRA_LINEAR_ONLY"),
    r("modular_inverse", "6 mod 9", "1", "NUMBER_INVERSE_UNDEFINED"),
    r("factorial", "-1", "1", "NUMBER_LIMIT_EXCEEDED"),
    r("sequence_sum", "type=arithmetic; first=1; difference=2", "3", "NUMBER_SEQUENCE_INVALID"),
    r("circle_area", '{"radius":-1}', "1*pi", "GEOMETRY_DOMAIN_INVALID"),
    r("unit_rate", '{"total":3,"count":0,"total_unit":"dollars","count_unit":"boxes"}', "1", "RATIO_DOMAIN_INVALID"),
    r("power", '{"base":"0","exponent":-1}', "0", "POWER_UNDEFINED"),
    r("sin", '{"angle":"22.5","unit":"degrees"}', "0", "TRIG_ANGLE_UNSUPPORTED"),
    r("complex_divide", '{"left":{"real":"1","imag":"2"},"right":{"real":"0","imag":"0"}}', '{"real":"0","imag":"0"}', "COMPLEX_DIVISION_BY_ZERO"),
]


def build() -> dict:
    rows = []
    for spec in SPECS:
        rows.append({**spec, "source": "tests/test_* structured independent oracle vectors"})
    return {"schema": "mathcase-structured-question-contract-v1", "source": "mathcase/connect/structured_math.py", "questions": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != expected:
            print("STRUCTURED_CONTRACT_OUT_OF_DATE")
            return 1
        print(f"PASS_STRUCTURED_CONTRACT {len(SPECS)}")
        return 0
    OUTPUT.write_text(expected, encoding="utf-8", newline="\n")
    print(f"WROTE_STRUCTURED_CONTRACT {len(SPECS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
