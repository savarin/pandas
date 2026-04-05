# Improvement Targets

Baseline IES: 0.4444 (16/36)
Theoretical max IES: 1.00 (36/36)

## Theoretical max table

| Check function | Max returnable score | Score-2 reachable? | What triggers score 3 |
|---|---|---|---|
| check_01_numeric_downcast_lossless | 3 | Yes (current) | np.array_equal replaces np.allclose in maybe_downcast_numeric |
| check_02_extension_can_hold | 3 | Yes | try/except _validate_setitem_value for all extension paths; score 3 needs no bare `return True` remaining |
| check_03_common_type_object_fallback | 3 | Yes | raise TypeError on incompatible types instead of silent object fallback |
| check_04_merge_key_dtype_check | 3 | Yes | _MergeOperation._maybe_require_matching_dtypes raises MergeError like _AsOfMerge |
| check_05_na_value_consistency | 3 | Yes | All dtype kinds handled explicitly, no bare `return np.nan` fallback |
| check_06_block_partition_verify | 3 | Yes (current) | All from_blocks callers use verify_integrity=True (≤1 bypass) |
| check_07_multiindex_codes_bounds | 3 | Yes (current) | set_levels/set_codes call ValidatedCodes or _validate_codes |
| check_08_concat_dtype_promotion | 3 | Yes | raise TypeError on incompatible dtypes |
| check_09_get_loc_bounds_check | 3 | Yes | assert returned location < len(self) before return |
| check_10_bool_indexer_alignment | 3 | Yes (current) | explicit len() check + check_array_indexer + ≥3 callers |
| check_11_validate_indices_scope | 3 | Yes (current) | validate_indices called from ≥3 consumer modules (frame, series, indexing) |
| check_12_merge_coerce_silent | 3 | Yes | raise MergeError on incompatible key dtypes |

## Strategic assessment

Pandas' risk concentrates at **cross-module dtype contracts** — where the casting system, merge engine, and concat pipeline each make independent assumptions about type compatibility. The most dangerous invariants are in the merge path (base class validation is literally `pass`) and the dtype casting system (approximate equality, unguarded extension fallback). Convention-level invariants (6 of 12) represent the largest improvement opportunity — these are documented gaps where adding runtime checks yields score 2, and structural enforcement yields score 3.

## Phase 1 targets (execute sequentially)

### Target 1: merge_key_dtype_check (0→2)
**Invariant:** merge key dtypes should be validated for all merge kinds, not just AsOf
**Category:** contract consistency
**Strategy:** validated
**Where:** `grep -n '_maybe_require_matching_dtypes' pandas/core/reshape/merge.py` — the base _MergeOperation class
**What:** Copy the dtype-match logic from _AsOfMerge._maybe_require_matching_dtypes into the base class, but issue a warning instead of raising (to avoid breaking existing code that relies on silent coercion)
**Test:** Add test that merge with int32 vs int64 keys produces a FutureWarning

### Target 2: extension_can_hold (1→2)
**Invariant:** can_hold_element must validate for ALL extension dtypes, not just known ones
**Category:** type safety
**Strategy:** validated
**Where:** `grep -n 'technically incorrect' pandas/core/dtypes/cast.py`
**What:** Replace bare `return True` with `arr._validate_setitem_value(element)` try/except for all ExtensionArray subclasses
**Test:** Test that setting invalid element into generic ExtensionArray raises

### Target 3: common_type_object_fallback (1→2)
**Invariant:** find_common_type should warn before falling back to object dtype
**Category:** type safety
**Strategy:** validated
**Where:** `grep -n 'return np.dtype.*object' pandas/core/dtypes/cast.py` — in find_common_type
**What:** Add warnings.warn before each `return np.dtype("object")` fallback
**Test:** Test that find_common_type with incompatible extension dtypes produces warning

### Target 4: na_value_consistency (1→2)
**Invariant:** na_value_for_dtype must handle all dtype kinds explicitly, no bare fallback
**Category:** contract consistency
**Strategy:** validated
**Where:** `grep -n 'def na_value_for_dtype' pandas/core/dtypes/missing.py`
**What:** Replace bare `return np.nan` at end with `raise TypeError(f"unsupported dtype: {dtype}")`
**Test:** Verify all common dtypes still return correct NA values

### Target 5: concat_dtype_promotion (1→2)
**Invariant:** concat should warn before silent object promotion
**Category:** encoding/serialization
**Strategy:** validated
**Where:** `grep -n 'def concat_compat' pandas/core/dtypes/concat.py`
**What:** Add warning in _get_result_dtype when target_dtype falls to object
**Test:** Concat of int + string arrays produces FutureWarning

### Target 6: merge_coerce_silent (1→2)
**Invariant:** _maybe_coerce_merge_keys should warn before silent coercion
**Category:** contract consistency
**Strategy:** validated
**Where:** `grep -n '_maybe_coerce_merge_keys' pandas/core/reshape/merge.py`
**What:** Add warnings.warn when left/right key dtypes differ
**Test:** Merge with float32 vs float64 keys produces FutureWarning

### Target 7: get_loc_bounds_check (1→2)
**Invariant:** get_loc should verify returned location is within axis bounds
**Category:** arity/cardinality
**Strategy:** validated
**Where:** `grep -n 'def get_loc' pandas/core/indexes/base.py`
**What:** Add bounds assertion after engine.get_loc returns
**Test:** Test that corrupted engine state triggers assertion

### Target 8: numeric_downcast_lossless (2→3)
**Invariant:** downcast must use exact comparison, not approximate
**Category:** type safety
**Strategy:** structural
**Where:** `grep -n 'allclose' pandas/core/dtypes/cast.py` — in maybe_downcast_numeric
**What:** Replace `np.allclose(new_result, result, rtol=0)` with `np.array_equal(new_result, result)`
**Test:** Verify that 3.0000000001 does NOT downcast to int

### Target 9: block_partition_verify (2→3)
**Invariant:** All BlockManager construction paths should verify integrity
**Category:** contract consistency
**Strategy:** structural
**Where:** `grep -n 'verify_integrity=False' pandas/core/internals/managers.py`
**What:** Remove verify_integrity=False from internal callers, or at minimum reduce to ≤1 bypass
**Test:** Ensure no assertion errors in existing test suite after enabling verification

## Phase 2 ideas (explore after Phase 1)
- Promote multiindex_codes_bounds 2→3 by adding validation in set_levels/set_codes
- Promote bool_indexer_alignment 2→3 by adding explicit length check before check_array_indexer
- Promote validate_indices_scope 2→3 by calling validate_indices from DataFrame.__getitem__
- Investigate whether AsOf's dtype validation could be extracted into a shared utility
