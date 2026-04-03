# Improvement Targets

Baseline IES: 0.5128 (20/39)
Theoretical max IES: 1.00

| Check function | Max returnable score | What triggers score 3 |
|---|---|---|
| check_01_block_shape_placement | 3 | Block uses frozen dataclass preventing shape mutation |
| check_02_column_coverage_partition | 3 | BlockPlacement structurally enforces partition |
| check_03_verify_integrity_mutations | 3 | All mutation methods call _verify_integrity |
| check_04_na_dtype_compatibility | 3 | All dtype classes define structural na_value |
| check_05_find_common_type | 3 | Returns proven-compatible type wrapper |
| check_06_categorical_codes_range | 3 | Codes use bounded integer type |
| check_07_masked_array_length | 3 | Data/mask in validated structure |
| check_08_tz_consistency_concat | 3 | Separate types for tz-aware and tz-naive |
| check_09_duplicate_merge_warning | 3 | UniqueIndex type prevents duplicates |
| check_10_multiindex_codes_range | 3 | Codes use bounded integer type |
| check_11_cow_ref_tracking | 3 | All block access through ref-counted wrapper |
| check_12_merge_key_dtype | 3 | Typed wrapper validates compatibility |
| check_13_concat_dtype_resolution | 3 | Type-safe dispatch |

## Strategic assessment

Risk concentrates in the convention-level invariants (6 of 13). The most improvable are those where validation exists in some paths but is bypassed in internal constructors (_simple_new) — categorical codes, masked array length, and column partition. Type safety invariants around dtype coercion (NA compatibility, tz concat) are also high-value. The hidden-invariant density is moderate — most are visible from code reading, but the tz concat fallback and duplicate merge cardinality are genuinely invisible.

## Phase 1 targets (execute sequentially)

### Target 1: categorical_codes_range (1→2)
**Invariant:** All Categorical codes must be in [-1, len(categories))
**Category:** input validation
**Strategy:** validated
**Where:** grep `def _simple_new` in `pandas/core/arrays/categorical.py`
**What:** Add bounds check in `_simple_new`: `if len(codes) and (codes.max() >= len(dtype.categories) or codes.min() < -1): raise ValueError`
**Test:** Test that `Categorical._simple_new(np.array([999]), dtype)` raises ValueError

### Target 2: masked_array_length (1→2)
**Invariant:** BaseMaskedArray data.length must equal mask.length
**Category:** arity/cardinality
**Strategy:** validated
**Where:** grep `def _simple_new` in `pandas/core/arrays/masked.py`
**What:** Add length check: `if len(values) != len(mask): raise ValueError("values and mask must have same length")`
**Test:** Test that `BaseMaskedArray._simple_new(np.array([1,2]), np.array([True]), IntegerDtype())` raises

### Target 3: column_coverage_partition (1→2)
**Invariant:** Every column 0..n-1 must be in exactly one block's mgr_locs
**Category:** contract consistency
**Strategy:** validated
**Where:** grep `def _verify_integrity` in `pandas/core/internals/managers.py`
**What:** Add overlap/gap check: collect all mgr_locs, verify len(set) == len(list) == n_columns
**Test:** Test that constructing BlockManager with overlapping placements raises

### Target 4: na_dtype_compatibility (1→2)
**Invariant:** na_value_for_dtype returns a value storable in that dtype
**Category:** type safety
**Strategy:** validated
**Where:** grep `def na_value_for_dtype` in `pandas/core/dtypes/missing.py`
**What:** Add explicit dtype family dispatch with clear comments about the NaN→float coercion for int/bool
**Test:** Verify na_value_for_dtype returns pd.NA for nullable int dtype

### Target 5: tz_consistency_concat (1→2)
**Invariant:** Mixing tz-aware and tz-naive in concat must raise, not fall to object
**Category:** contract consistency
**Strategy:** validated
**Where:** grep `def _get_common_dtype` in `DatetimeTZDtype` class in `pandas/core/dtypes/dtypes.py`
**What:** When tz values differ, raise TypeError instead of returning None (which falls to object)
**Test:** Test that concat of tz-aware and tz-naive DatetimeIndex raises TypeError

### Target 6: duplicate_merge_warning (1→2)
**Invariant:** Merge on duplicate keys should warn about m×n row expansion
**Category:** input validation
**Strategy:** validated
**Where:** grep `def _get_join_result` or the merge main path in `pandas/core/reshape/merge.py`
**What:** Add a UserWarning when both left and right keys have duplicates and result is larger than max(left, right)
**Test:** Test that merge with duplicate keys on both sides issues a warning

### Target 7: block_shape_placement (2→3)
**Invariant:** Block shape must match placement length
**Category:** contract consistency
**Strategy:** structural
**Where:** grep `class Block` in `pandas/core/internals/blocks.py`
**What:** Add `__init_subclass__` or `__post_init__` validation on Block that structurally prevents shape/placement mismatch. Or use a frozen dataclass.
**Test:** Existing tests should continue to pass

## Phase 2 ideas (explore after Phase 1)
- Promote find_common_type from validated(2) to structural(3) via NewType wrapper
- Add bounds-checking to MultiIndex codes in slicing operations (currently only at construction)
- Strengthen CoW ref tracking to make bypassing structurally impossible
- Promote verify_integrity_mutations from validated(2) to structural(3) by making all mutations return new manager
- Add structural tz-aware/tz-naive type distinction in DatetimeArray
