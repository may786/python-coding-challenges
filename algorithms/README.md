# Data structures and algorithms

Nine reference implementations with complexity notes and tests.

## Features
- Min stack: constant-time operations
- BFS: O(V+E)
- Dijkstra: O((V+E) log V)
- Merge sort: O(n log n)
- Top-k heap and hash-map pair lookup
- Disjoint-set union: amortized inverse-Ackermann operations
- Topological sort: O(V+E) time, detects cyclic dependencies
- LRU cache: O(1) average get and put with bounded capacity

## Project structure
- `algorithms.py` — solutions
- `test_algorithms.py` — tests

## Local setup and verification

```sh
python -m unittest discover -s algorithms -v  # from repository root
```

## Quality and scope

The CI workflow executes the included tests on pushes and pull requests. See the Actions tab for actual run results. This is an AI-assisted original portfolio demonstration or learning project; it uses synthetic data and does not claim production deployment.

Graphs use comparable string node identifiers; no negative weights.

## Practice tasks

- Model network connectivity with disjoint sets.
- Order a build pipeline with the dependency sorter, and detect cycles.
- Simulate a bounded API response cache using the LRU implementation.

Try solving each task before reviewing the reference implementation. Twelve tests include empty inputs, invalid identifiers, cyclic dependencies and cache eviction.
