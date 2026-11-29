"""Focused controls for the independent midpoint checker."""

from check_independent_integer_control import coordinate_case, direct_case


def main() -> None:
    right = direct_case((1, 0), (0, 2))
    assert right["dot"] == 0
    assert right["equal"] and right["residual_identity"]
    shifted = coordinate_case((7, -3), (1, 0), (0, 2))
    assert shifted["equal"]

    damaged = direct_case((1, 0), (1, 2))
    assert damaged["dot"] == 1
    assert not damaged["equal"] and damaged["residual_identity"]
    assert damaged["four_squared_distances"] == [8, 4, 4]
    print("PASS: right-angle equality and non-right rejection controls")


if __name__ == "__main__":
    main()
