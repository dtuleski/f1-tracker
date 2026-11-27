"""Hypothesis profiles (PBT-08).

- ``ci`` (default for ./test.sh): derandomized, so every run uses the same
  seed and results are reproducible. Failures print the shrunk example and a
  ``@reproduce_failure`` line.
- ``dev``: random seeds (Hypothesis prints the seed on failure), more examples.

Pick one with HYPOTHESIS_PROFILE=ci|dev.
"""

import os

from hypothesis import HealthCheck, settings

settings.register_profile(
    "ci",
    derandomize=True,
    max_examples=200,
    deadline=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "dev",
    max_examples=500,
    deadline=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))
