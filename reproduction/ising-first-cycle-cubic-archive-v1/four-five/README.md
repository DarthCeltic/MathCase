# Four- and five-vertex counts in the cubic archive

This exact finite screen covers all 278 archived rows at orders 24, 26, and 28. It records the boundary histogram of every four- and five-vertex subset in each graph. There were zero positive margins among 830 tested interior bins for four marked vertices and 1,112 for five marked vertices. The closest margins were −16,506 and −122,967. Here the margin is the product of the neighboring counts minus the square of the middle count.

The [original inputs and their sources](../SOURCES.md) identify the three graph6 files. Save the unchanged files for orders 24, 26, and 28 together. From this directory, with Python 3.10 or later:

~~~text
python -I -B verify_all_graphs.py all-graphs-k45.json --graph-dir PATH_TO_GRAPH6_FILES
python -I -B verify_all_graphs.py damaged-all-graphs-k45.json --graph-dir PATH_TO_GRAPH6_FILES
python -I -B scan_all_graphs.py PATH_TO_GRAPH6_FILES --output replay.json
~~~

The first command checks the source fingerprints and accepts the [saved results](all-graphs-k45.json). The second exits 1 on the changed receipt. The last recomputes the exact histograms and must match the saved results byte for byte. The original normal and optimized producer runs produced identical bytes. The graph6 files come from Klas Markström's archive.

The counts concern those three archived files. [Three-vertex result and written derivation](../README.md) · [Checksums](SHA256SUMS)
