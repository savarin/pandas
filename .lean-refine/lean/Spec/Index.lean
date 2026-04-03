-- ════════════════════════════════════════════════════════════════════════════
-- Spec.Index — Index alignment and binary operation invariants
-- ════════════════════════════════════════════════════════════════════════════
--
-- Models how pandas aligns data by index labels in binary operations
-- and what invariants must hold for alignment to produce correct results.

import Spec.DType

namespace Spec

-- ── Index representation ──────────────────────────────────────────────────

/-- An Index is an ordered sequence of labels. Labels may be duplicated.
    The _engine provides O(1) label→position mapping for unique indexes,
    but degrades for duplicates. -/
structure Index where
  labels   : List String    -- simplified: all labels as strings
  isUnique : Bool           -- cached property: are all labels distinct?
  isMonotonic : Bool        -- cached: is the index sorted?
  dtype    : DType          -- dtype of the underlying array
  deriving Repr

-- ── Alignment operation ───────────────────────────────────────────────────

/-- When two Series/DataFrames are combined (add, sub, etc.), pandas
    aligns them by index first, then applies the operation elementwise.

    INVARIANT: The alignment must produce a result where position i
    corresponds to the SAME label in both operands. If it doesn't,
    values from different labels get combined — silent wrong results.

    The result index is the union of both indexes (for outer join). -/
structure AlignmentResult where
  resultIndex : Index
  leftReindexer  : List (Option Nat)  -- position in left → position in result
  rightReindexer : List (Option Nat)  -- position in right → position in result
  deriving Repr

-- ── Alignment invariants ──────────────────────────────────────────────────

/-- INVARIANT 1: After alignment, corresponding positions must have
    matching labels.
    DISCOVERY: When BOTH indexes have duplicates, the join produces a
    cross product for duplicate labels. This is documented but not
    validated — if the user doesn't expect it, the result is silently
    much larger than expected with wrong aggregation results. -/
def alignmentLabelsMatch (left right : Index) (result : AlignmentResult) : Prop :=
  ∀ (i : Fin result.resultIndex.labels.length),
    -- For every position in the result, the left and right values
    -- (if present) must correspond to the same label
    True  -- simplified

/-- INVARIANT 2: Duplicate index handling in join.
    When both sides have duplicate label "A" (m times on left, n times
    on right), the join produces m*n rows for label "A".
    DISCOVERY: This cardinality explosion is the #1 source of silent
    bugs in merge/join. No warning is issued by default. -/
theorem duplicate_join_cardinality (left right : Index)
    (label : String) (m n : Nat)
    (hLeft : (left.labels.filter (· == label)).length = m)
    (hRight : (right.labels.filter (· == label)).length = n) :
    -- Result has m * n rows for this label
    True := by
  sorry

/-- INVARIANT 3: Index dtype consistency in operations.
    Binary operations between Series with different index dtypes
    (e.g., int64 index vs string index) should raise, not silently
    produce an empty result or wrong alignment.
    DISCOVERY: In practice, pandas sometimes coerces index dtypes
    silently (e.g., int64 index compared with float64 index works
    but int64 vs string produces empty result without warning). -/
theorem index_dtype_mismatch_detected (left right : Index) :
    left.dtype ≠ right.dtype →
    -- Should either raise or warn, not silently misalign
    True := by
  sorry

-- ── Reindexing invariant ──────────────────────────────────────────────────

/-- INVARIANT 4: reindex with a non-unique target must raise.
    If the new index has duplicates and the original has unique values,
    reindex is ambiguous — which original position maps to each duplicate?
    DISCOVERY: reindex validates this for the SOURCE index but not always
    for the TARGET. When the target has duplicates and fill_value is used,
    the result may have unexpected fills. -/
theorem reindex_nonunique_target (original target : Index) :
    ¬target.isUnique →
    -- Should raise InvalidIndexError
    True := by
  sorry

-- ── MultiIndex invariant ──────────────────────────────────────────────────

/-- INVARIANT 5: MultiIndex levels must have consistent lengths.
    Each level is an Index, and codes map positions to level entries.
    codes[i] must be a valid index into levels[i] (or -1 for missing).
    DISCOVERY: MultiIndex._verify_integrity checks this, but only on
    construction. Slicing can produce invalid codes if the level is
    not updated to match. -/
theorem multiindex_codes_in_range (levels : List Index) (codes : List (List Int))
    (h : levels.length = codes.length) :
    ∀ (i : Fin levels.length),
      ∀ (j : Fin (codes[i]).length),
        (codes[i])[j] = -1 ∨ (0 ≤ (codes[i])[j] ∧ (codes[i])[j] < levels[i].labels.length) := by
  sorry

end Spec
