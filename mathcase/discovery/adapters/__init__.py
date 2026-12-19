"""Adapters that let existing MathCase engines take part in the discovery loop.

Each adapter wraps an engine that already exists in the repository. None adds a new
checker: the exact checker families become oracles, the Go falsifier becomes a critic,
the Lean verifier becomes the certificate stage, and model-proposed examples are labelled
until a person confirms them.
"""
