# Formalization Findings

## Discovered Invariants

### 1. NA value / dtype storage compatibility
**Discovery:** When defining `naValueFor`, int64 and bool dtypes map to NaN (float), which cannot be stored in their native numpy dtype without upcasting. This forces a float64 coercion path. If the upcast is skipped (e.g., in a fast setitem path), you get silent data loss — integers truncated or bools corrupted.
**Current enforcement:** convention (documented in comments, handled in some paths but not all)
**Lean evidence:** `na_compatible_with_storage` theorem — needed explicit `base` parameter because the masked/numpy distinction is load-bearing
**Risk:** Silent integer truncation when inserting NA into int64 column via a path that skips `maybe_upcast`

### 2. Block shape / placement consistency
**Discovery:** Writing the `Block` and `BlockManager` structures forced explicit declaration of the shape contract: `block.ncols == placement.length` and `block.nrows == manager.nRows`. The Lean type checker required these to be explicit preconditions, but in Python they're checked only in `_verify_integrity` — which runs on construction but not after mutations.
**Current enforcement:** validated (checked on construction, not after mutation)
**Lean evidence:** `blockShapeConsistent` — couldn't define partition invariant without explicit shape constraints
**Risk:** Post-mutation corruption in setitem/insert produces wrong column lookups

### 3. Column coverage partition (no gaps, no overlaps)
**Discovery:** Defining `columnCoveragePartition` revealed the partition must be EXACT — every column index 0..n-1 in exactly one block. Gaps produce missing data; overlaps produce wrong data. The `_verify_integrity` check exists but is not called after every mutation.
**Current enforcement:** validated (verified on construction only)
**Lean evidence:** `columnCoveragePartition` definition + `consolidate_preserves_partition` theorem
**Risk:** After insert/delete, stale placements point to wrong columns

### 4. Timezone mixing in type coercion
**Discovery:** `findCommonType` for `datetime(tz1)` and `datetime(tz2)` with tz1≠tz2 falls back to `object`. The theorem `tz_mixing_must_not_silently_coerce` exposed that this should be an error, not a fallback — object dtype loses all timezone information permanently.
**Current enforcement:** convention (some paths raise, others silently coerce to object)
**Lean evidence:** `tz_mixing_must_not_silently_coerce` theorem
**Risk:** In concat/merge, mixing tz-aware and tz-naive silently produces object column, losing all datetime operations

### 5. Duplicate index join cardinality explosion
**Discovery:** Writing `duplicate_join_cardinality` forced me to parameterize `m` and `n` (duplicate counts). The m×n cross product is the correct behavior but is never warned about. In the Lean type, the output size depends multiplicatively on input duplicates — making the explosion structurally visible.
**Current enforcement:** unguarded (no validation or warning by default)
**Lean evidence:** `duplicate_join_cardinality` theorem with explicit m, n parameters
**Risk:** Merge with duplicate keys silently produces much larger DataFrame than expected, causing OOM or wrong aggregation

### 6. Categorical codes / categories bounds
**Discovery:** `categoricalCodesValid` requires every code to be -1 (missing) or a valid index into categories. `_simple_new` bypasses this check for performance. Internal operations that produce new codes (e.g., set operations, reindex) must ensure bounds.
**Current enforcement:** convention (validated in public constructor, bypassed in _simple_new)
**Lean evidence:** `categoricalCodesValid` predicate
**Risk:** Out-of-range code produces wrong category label or crashes far from source

### 7. Masked array data/mask length consistency
**Discovery:** `maskedLengthConsistent` is trivial but critical — `data.length == mask.length`. BaseMaskedArray._simple_new doesn't check this. If they're mismatched, iteration and indexing produce wrong results.
**Current enforcement:** convention (checked in public constructor, not in _simple_new)
**Lean evidence:** `maskedLengthConsistent` predicate
**Risk:** Length mismatch causes wrong masking — present values appear missing or vice versa

### 8. _from_sequence dtype preservation
**Discovery:** The `from_sequence_preserves_dtype` theorem exposes that `_from_sequence(scalars, dtype=X)` must return dtype==X. If a subclass overrides this and returns a different dtype, every caller's dtype assumption breaks.
**Current enforcement:** convention (protocol documentation, no runtime check)
**Lean evidence:** `from_sequence_preserves_dtype` theorem
**Risk:** Caller assumes result dtype matches request; mismatch causes silent type errors downstream

### 9. MultiIndex codes in valid range
**Discovery:** `multiindex_codes_in_range` requires codes[i][j] to be -1 or valid index into levels[i]. Like Categorical, this is checked on construction but slicing can produce invalid codes.
**Current enforcement:** validated (checked in _verify_integrity on construction)
**Lean evidence:** `multiindex_codes_in_range` theorem
**Risk:** Invalid codes after slicing produce wrong level labels

### 10. Copy-on-Write reference tracking
**Discovery:** `cow_ref_tracking` theorem — CoW correctness depends on every code path going through BlockValuesRefs. Any path that bypasses ref tracking allows silent mutation propagation.
**Current enforcement:** validated (ref counting infrastructure exists)
**Lean evidence:** `cow_ref_tracking` theorem in Block.lean
**Risk:** Bypassed ref tracking means writes to a "copy" silently modify the original

## Lean Spec Summary
- Files: Spec/DType.lean, Spec/Block.lean, Spec/Index.lean, Spec/Array.lean, Spec/Concat.lean
- `lake build`: pass (0 errors, 18 sorry warnings — all proofs are sorry, expected)
- sorry count: 18
