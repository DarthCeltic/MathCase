# Published square-torus Ising coefficient comparison

This finite check compares two MathCase calculations with the exact square-grid tables published by Roland Häggkvist, Anders Rosengren, Daniel Andrén, Petras Kundrotas, Per Håkan Lundow, and Klas Markström. The tables give zero-field energy counts summed over all magnetizations. Their data page permits noncommercial use with citation to the paper and the page. [2004 paper](https://doi.org/10.1103/PhysRevE.69.046104) · [Authors’ data and terms](http://abel.math.umu.se/~klasm/Data/ising/)

## What the comparison checks

For a state on a graph with `m` edges, the energy in the Andrén–Markström convention is `E = m − 2b`, where `b` is the number of edges across the spin cut. Magnetization is `M = 2k − |V|` when `k` vertices are marked. The coefficient of `x^E y^M` in the bivariate Ising polynomial is the joint count. Setting `y = 1` sums over every `M`. Taking the `y^0` coefficient keeps only half-filled states. [Andrén–Markström, Definitions 2.1–2.3](https://doi.org/10.1016/j.dam.2009.02.021)

- **4×4.** Direct enumeration of all 65,536 assignments agrees with the joint transfer. Summing the joint counts over magnetization matches the published zero-field table at all 33 energy indices, including zero bins.
- **8×8.** The joint transfer matches the published zero-field table at each of the 13 energy indices from −128 through −104. The three selected half-filled entries match the separate MathCase replay.

| Cut edges | Energy | Half-filled count | Zero-field total |
| ---: | ---: | ---: | ---: |
| 116 | −104 | 37,504 | 145,408 |
| 118 | −108 | 2,048 | 17,920 |
| 120 | −112 | 1,920 | 4,672 |

At these three indices, the middle count squared is below the product of its neighbors in both columns. The half-filled inequality on the wider family is the subject of the separate MathCase preprint. [Fixed-density statement and proof evidence](../ising-fixed-density-log-concavity-v1/README.md)

## Replay

Save the original [4×4](http://abel.math.umu.se/~klasm/Data/ising/ising_x_c4xc4.dat.gz) and [8×8](http://abel.math.umu.se/~klasm/Data/ising/ising_x_c8xc8.dat.gz) exact gzip tables in one local folder. From this package directory, run:

```sh
python -I -B compare_square_tori.py PATH_TO_TABLES
```

The checker verifies both source-file fingerprints, computes the joint counts with exact integers, and rejects a comparison table with one count moved between energies. Expect `PASS_FINITE_ISING_SOURCE_COMPARISON`. [Recorded output](comparison.json) · [Package checksums](SHA256SUMS)
