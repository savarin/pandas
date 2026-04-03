# Iteration Log

## Iteration 1: Categorical codes bounds in _simple_new
**Hypothesis:** Adding bounds checking to Categorical._simple_new should promote codes_range from convention(1) to validated(2)
**Change:** Added `codes.max() >= len(dtype.categories) or codes.min() < -1` check in _simple_new (categorical.py:383-389)
**Result:** IES 0.5128 → 0.5385 (+0.0257), 7 insertions. Matched expectations — check now sees validation in _simple_new path.
