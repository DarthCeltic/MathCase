"""Small controls for the exact-sieve audit."""

from audit_exact_sieve import primes_one_mod_24, verify_record


def main() -> None:
    prefix = list(primes_one_mod_24(100_000))
    assert prefix[:5] == [73, 97, 193, 241, 313]
    assert all(n % 24 == 1 for n in prefix)
    valid = {"n": 73, "a": 1, "u": 1, "s": 37, "v": 74, "c": 111, "alpha": 1}
    try:
        verify_record({**valid, "alpha": 2}, 73)
    except ValueError:
        pass
    else:
        raise AssertionError("damaged witness was accepted")
    print("PASS: exact-sieve prefix and damaged-row controls")


if __name__ == "__main__":
    main()
