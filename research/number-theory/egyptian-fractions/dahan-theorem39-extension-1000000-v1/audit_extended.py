import hashlib, json, math, sys

def prime(n):
    if n < 2: return False
    if n % 2 == 0: return n == 2
    d = 3
    while d*d <= n:
        if n % d == 0: return False
        d += 2
    return True

def require(condition, message):
    if not condition:
        raise ValueError(f"INVALID_REPLAY: {message}")


def main(path):
    raw = open(path, 'rb').read()
    d = json.loads(raw)
    require(isinstance(d, dict), 'top level must be an object')

    count = d.get('count')
    successes = d.get('successes')
    failures = d.get('failures')
    records = d.get('records')
    require(type(count) is int and count > 0, 'count must be a positive integer')
    require(type(successes) is int and type(failures) is int,
            'successes and failures must be integers')
    require(isinstance(records, list), 'records must be a list')
    require(len(records) == count,
            f'record count {len(records)} does not equal declared count {count}')
    require(successes == count and failures == 0,
            'this audit expects every requested row to have a witness')
    require(successes + failures == count,
            'success/failure totals do not equal count')
    require(records, 'records must not be empty')
    require(d.get('first_n') == records[0].get('n'),
            'declared first_n does not match the first record')
    require(d.get('last_n') == records[-1].get('n'),
            'declared last_n does not match the last record')

    pairs = d.get('pairs')
    require(isinstance(pairs, str) and '<=' in pairs,
            'pairs must declare a numeric upper bound')
    try:
        bound = int(pairs.rsplit('<=', 1)[1].strip())
    except ValueError as exc:
        raise ValueError('INVALID_REPLAY: pairs bound is not an integer') from exc
    require(bound > 0, 'pairs bound must be positive')

    prev = 0
    for index, row in enumerate(records):
        require(isinstance(row, dict), f'record {index} is not an object')
        required = ('n', 'u', 'a', 's', 'v', 'c', 'alpha')
        require(all(key in row for key in required),
                f'record {index} is missing a witness field')
        n, u, a, s, v, c, alpha = (row[k] for k in required)
        require(all(type(value) is int for value in (n, u, a, s, v, c, alpha)),
                f'record {index} contains a non-integer witness field')
        require(n > prev and n % 24 == 1 and prime(n),
                f'record {index} has an invalid or out-of-order prime n')
        prev = n
        require(1 <= u <= bound and 1 <= a <= bound and math.gcd(u, a) == 1,
                f'record {index} violates the coprime pair bound')
        require(s > 0 and v > 0 and c > 0 and alpha > 0,
                f'record {index} has a non-positive reconstructed value')
        require((a * n + u) % s == 0 and (s + 1) % (4 * u * a) == 0,
                f'record {index} fails the divisor/congruence checks')
        require(v == (a * n + u) // s and (u + v) % a == 0 and c == (u + v) // a,
                f'record {index} fails the reconstruction checks')
        require((n + c) % (4 * u * v) == 0 and alpha == (n + c) // (4 * u * v),
                f'record {index} fails the alpha check')
        require(4 * a * alpha * u * v - u - v == a * n,
                f'record {index} fails the Egyptian-fraction identity')

    print(json.dumps({
        'status': 'PASS',
        'count': count,
        'observed_records': len(records),
        'successes': successes,
        'failures': failures,
        'first_n': d['first_n'],
        'last_n': d['last_n'],
        'result_sha256': hashlib.sha256(raw).hexdigest(),
    }, indent=2))

if __name__ == '__main__': main(sys.argv[1])
