# Formalization Findings

## Discovered Invariants

### 1. NA Value / Dtype Consistency
**Discovery:** Writing `canonicalNA` forced explicit mapping from each dtype to its NA sentinel. Code reading showed `na_value_for_dtype` exists, but formalization revealed the return value is context-dependent — some code paths return `np.nan` for int dtype instead of `pd.NA`.
**Current enforcement:** convention (1) — documented in various places but not structurally enforced
**Lean evidence:** `canonicalNA` function in DtypeCasting.lean; `na_preservation` theorem requires stating what NA type each dtype produces
**Risk:** Silent data corruption when NA markers cross dtype boundaries (e.g., NaN in an int column becomes 0 or garbage)

### 2. Lossless Cast Roundtrip
**Discovery:** The `lossless_roundtrip` theorem signature required declaring that cast(cast(x, target), source) = x. This forced examination of `maybe_downcast_numeric` which uses `np.allclose` — an approximate check, not exact equality.
**Current enforcement:** validated (2) — runtime check exists but uses approximation
**Lean evidence:** `lossless_roundtrip` theorem; `classifyCast` function that distinguishes narrowing from lossless
**Risk:** Float→int casting accepts "close enough" values that are semantically different (e.g., 3.0000000001 → 3)

### 3. ExtensionDtype can_hold_element Gap
**Discovery:** Writing `CanHoldContract` as a structure required both `preservesValue` and `preservesDtype` fields. The code only checks dtype preservation and admits (in a comment at cast.py:1634) that it returns True without validation for unknown extension dtypes.
**Current enforcement:** unguarded (0) — comment acknowledges the gap
**Lean evidence:** `CanHoldContract` structure; `can_hold_requires_both` theorem
**Risk:** Setting invalid elements into ExtensionArray blocks silently succeeds

### 4. Block-Manager Partition Invariant
**Discovery:** Writing `isPartition` as a formal predicate (every column index exactly once, no gaps, no overlaps) revealed that `from_blocks()` bypasses `_verify_integrity()`. The Lean type couldn't be made constructive without assuming the invariant.
**Current enforcement:** validated (2) — `_verify_integrity()` exists but has bypass paths
**Lean evidence:** `isPartition` predicate; `from_blocks_unsafe` theorem
**Risk:** Block/column misalignment after internal operations that skip verification

### 5. Merge Key Dtype Validation
**Discovery:** Writing `validateKey` forced branching on merge kind. This made the asymmetry explicit: AsOf validates, all others don't. The base class `_maybe_require_matching_dtypes()` is literally `pass`.
**Current enforcement:** unguarded (0) — no validation for regular merges
**Lean evidence:** `requiresStrictKeys` function; `key_validation_should_be_uniform` theorem
**Risk:** Merge with int32 vs int64 keys silently coerces, potentially producing wrong matches via factorizer hash behavior

### 6. Cross-Dtype NA Matching in Merge
**Discovery:** The `na_matching_requires_same_na_kind` theorem required stating what happens when left key uses NaN and right key uses None. They have different hash values but both represent "missing."
**Current enforcement:** convention (1) — documented but not enforced
**Lean evidence:** `canonicalNA` applied to `MergeKeyPair`
**Risk:** NA-NA matches across different NA kinds produce unpredictable join results

### 7. MultiIndex Codes-Levels Bounds
**Discovery:** Writing `codesInBounds` as a predicate and requiring `Inhabited` for `get!` access revealed the empty-array edge case — `ValidatedCodes` skips validation when `len(code)` is falsy.
**Current enforcement:** validated (2) — checked at construction, not after mutations
**Lean evidence:** `codesInBounds` predicate in IndexConsistency.lean
**Risk:** Level modifications after construction can invalidate codes without detection

### 8. get_loc Return Bounds
**Discovery:** The `LocResult` inductive type with `locResultBounded` predicate forced stating what "valid" means for each return form. The code returns slices from monotonic indexes without verifying the slice endpoints are within axis bounds.
**Current enforcement:** convention (1) — callers assume bounds are correct
**Lean evidence:** `locResultBounded` function; `get_loc_returns_bounded` theorem
**Risk:** Unbounded slice from get_loc applied to wrong-sized DataFrame produces silent truncation

## Lean Spec Summary
- Files: DtypeCasting.lean, BlockManager.lean, MergeContract.lean, IndexConsistency.lean
- `lake build`: pass (0 errors, warnings for `sorry` and unused vars as expected)
- sorry count: 7 (all proofs are sorry — this is expected)
