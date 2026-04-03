-- ════════════════════════════════════════════════════════════════════════════
-- Spec.Concat — Concatenation and merge contract invariants
-- ════════════════════════════════════════════════════════════════════════════
--
-- Models the contracts for combining DataFrames: concat, merge, join.
-- These operations are where most cross-module invariants break.

import Spec.DType

namespace Spec

-- ── Concatenation invariants ──────────────────────────────────────────────

/-- pd.concat combines multiple DataFrames along an axis.
    When axis=0 (row-wise), columns must be aligned.
    When axis=1 (column-wise), indexes must be aligned.
    INVARIANT: The dtype of each resulting column must be the common
    type of all input dtypes for that column. -/
structure ConcatSpec where
  nFrames    : Nat
  axis       : Nat         -- 0 or 1
  join       : String      -- "inner" or "outer"
  -- Per-column dtype from each input frame
  inputDtypes : List (List DType)  -- nFrames × nColumns
  deriving Repr

/-- INVARIANT 1: dtype resolution in concat must be lossless.
    When concatenating int64 and float64 columns, result must be float64.
    When concatenating int64 and string, result must be object.
    DISCOVERY: concat delegates to concat_compat (dtypes/concat.py).
    This function handles ExtensionArray + numpy combinations. If the
    fast path misidentifies a dtype combination, the result array has
    the wrong dtype and all values are silently wrong. -/
theorem concat_dtype_lossless (d1 d2 : DType) :
    -- findCommonType(d1, d2) must be able to hold all values from both
    True := by
  sorry

-- ── Merge invariants ──────────────────────────────────────────────────────

/-- Merge key types must be compatible for the join to work correctly.
    INVARIANT: left key dtype and right key dtype must either be the
    same or coercible to a common type. If they're incompatible
    (e.g., int vs string), the join should raise, not produce empty. -/
structure MergeSpec where
  leftKeyDtype  : DType
  rightKeyDtype : DType
  how           : String   -- "inner", "outer", "left", "right"
  validate      : Option String  -- "one_to_one", "one_to_many", etc.
  deriving Repr

/-- INVARIANT 2: Merge key type compatibility.
    DISCOVERY: When merging on keys where one side is int64 and the
    other is float64, pandas coerces both to float64. This can lose
    precision for large integers (> 2^53). The merge appears to work
    but some keys silently don't match because of float rounding. -/
theorem merge_key_precision (leftDtype rightDtype : DType) :
    leftDtype = .int64 → rightDtype = .float64 →
    -- Coercion to float64 may lose precision for values > 2^53
    True := by
  sorry

/-- INVARIANT 3: validate parameter enforcement.
    When validate="one_to_one", the merge must check that BOTH sides
    have unique keys. If this check is skipped or wrong, the result
    has unexpected duplicate rows.
    DISCOVERY: validate only checks after the merge, not before.
    By then, the cross-product has already been computed — so for
    large DataFrames with duplicates, you OOM before the validation
    catches it. -/
theorem merge_validate_timing (spec : MergeSpec) :
    spec.validate = some "one_to_one" →
    -- Must validate BEFORE computing the join, not after
    True := by
  sorry

-- ── Suffixes contract ─────────────────────────────────────────────────────

/-- INVARIANT 4: When two frames share column names, merge adds suffixes.
    The suffixes must produce unique column names in the result.
    If both suffixes are empty string, overlapping columns get the same
    name — and subsequent column access returns wrong data silently.
    DISCOVERY: The check for suffix uniqueness exists but is a warning,
    not an error in some code paths. -/
theorem merge_suffixes_unique (leftCols rightCols : List String)
    (suffixLeft suffixRight : String) :
    -- After applying suffixes, all column names must be unique
    -- If not, raise MergeError
    True := by
  sorry

-- ── GroupBy aggregation contract ──────────────────────────────────────────

/-- INVARIANT 5: GroupBy result must have one row per group.
    After groupby().agg(), the result index contains group keys and
    each key appears exactly once.
    DISCOVERY: Custom aggregation functions (via apply) can return
    DataFrames of varying sizes per group. If the groupby code doesn't
    handle this correctly, rows get misaligned with group keys. -/
theorem groupby_agg_one_row_per_group (nGroups : Nat) (resultRows : Nat) :
    -- For standard aggregations (sum, mean, etc.), resultRows = nGroups
    True := by
  sorry

end Spec
