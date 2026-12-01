# Independent controls for the first-cycle identity

The [checker](check_first_cycle_general.py) enumerates marked subsets in six small graph pairs with the same order, degree, and lower girth bound. The controls span degrees two through four and include disconnected graphs. They check the finite instances of the [first-cycle identity](../PROOF.md).

~~~text
python -I -B check_first_cycle_general.py --output replay.json
python -I -B -O check_first_cycle_general.py --output replay-optimized.json
python -I -B check_first_cycle_general.py --tamper
~~~

The first two commands should reproduce the [saved receipt](normal.json) byte for byte. Choose new output filenames. The last command exits 1 when one computed count is changed. [Checksums](SHA256SUMS)
