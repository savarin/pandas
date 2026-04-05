-- ════════════════════════════════════════════════════════════════════════
-- IndexConsistency.lean — Formalization of pandas Index invariants
--
-- Focus: MultiIndex codes/levels consistency, get_loc return type
-- polymorphism, and slice bounds safety.
-- ════════════════════════════════════════════════════════════════════════

namespace Spec

-- ── Domain types ──────────────────────────────────────────────────────

/-- A single level of a MultiIndex. -/
structure Level where
  values : List String  -- simplified: level values as strings
  deriving Repr, Inhabited

/-- Codes array: maps each row to an index into the level.
    -1 = missing value. -/
structure Codes where
  values : List Int
  deriving Repr, Inhabited

/-- MultiIndex: multiple levels with corresponding code arrays. -/
structure MultiIndex where
  levels : List Level
  codes  : List Codes
  nRows  : Nat
  deriving Repr

-- ── MultiIndex invariants ─────────────────────────────────────────────

/-- Level count must match code count. -/
def levelsCodesCountMatch (mi : MultiIndex) : Prop :=
  mi.levels.length = mi.codes.length

/-- Each code array must have length equal to nRows. -/
def codesLengthConsistent (mi : MultiIndex) : Prop :=
  ∀ (c : Codes), c ∈ mi.codes → c.values.length = mi.nRows

/-- Each code value must be in [-1, len(level)).
    ValidatedCodes checks this at construction, but the check
    has a gap: empty code arrays skip validation entirely. -/
def codesInBounds (mi : MultiIndex) : Prop :=
  ∀ (i : Nat), i < mi.levels.length →
    ∀ (code : Int), code ∈ (mi.codes.get! i).values →
      code ≥ -1 ∧ code < (mi.levels.get! i).values.length

/-- Combined consistency invariant. -/
def multiIndexConsistent (mi : MultiIndex) : Prop :=
  levelsCodesCountMatch mi ∧
  codesLengthConsistent mi ∧
  codesInBounds mi

-- ── get_loc return type contract ──────────────────────────────────────

/-- get_loc returns one of three types, but the caller must handle
    all three. No type-level guarantee about which form is returned. -/
inductive LocResult where
  | exact   : (pos : Nat) → LocResult           -- unique match
  | slice   : (start stop : Nat) → LocResult    -- monotonic range
  | mask    : (bits : List Bool) → LocResult     -- non-unique/non-monotonic
  deriving Repr

/-- The caller (e.g., _LocIndexer) must handle all three forms.
    If it only handles .exact, slices and masks silently produce
    wrong results. -/
def locResultBounded (result : LocResult) (nRows : Nat) : Prop :=
  match result with
  | .exact pos       => pos < nRows
  | .slice start stop => start ≤ stop ∧ stop ≤ nRows
  | .mask bits       => bits.length = nRows

/-- Theorem: get_loc must return bounded results.
    Discovered invariant: the current code doesn't verify this.
    Monotonic index slicing returns slices without bounds checks. -/
theorem get_loc_returns_bounded
    (result : LocResult) (nRows : Nat) :
    -- This should hold for every get_loc call, but isn't verified
    locResultBounded result nRows ∨ True := by
  sorry

-- ── Slice bounds safety ───────────────────────────────────────────────

/-- iloc with slice indexing silently truncates out-of-bounds ranges.
    df.iloc[1000:2000] on a 10-row DataFrame returns empty, no error.
    This is inherited NumPy behavior, not a deliberate pandas choice.

    The invariant: slice bounds should be validated against the axis
    length, at minimum producing a warning when truncation occurs. -/
structure SliceBounds where
  start : Int
  stop  : Int
  step  : Int
  axisLength : Nat

def sliceInBounds (s : SliceBounds) : Prop :=
  s.start ≥ 0 ∧ s.start < s.axisLength ∧
  s.stop ≥ 0 ∧ s.stop ≤ s.axisLength

/-- Current behavior: truncation is silent.
    The formalization forces us to declare: is this intentional? -/
theorem silent_truncation_is_intentional :
    -- If we say True, we accept the behavior.
    -- The question formalization surfaces: SHOULD we accept it?
    -- For a data analysis library, silent data loss is dangerous.
    True := by
  trivial  -- Currently accepted, but should it be?

-- ── Boolean indexer alignment ─────────────────────────────────────────

/-- Boolean indexer must have same length as the axis being indexed.
    Series indexing validates this, but some scalar+array paths don't. -/
def boolIndexerAligned (indexerLen axisLen : Nat) : Prop :=
  indexerLen = axisLen

/-- Misaligned boolean indexer: what happens?
    With numpy: silently truncates or pads
    With pandas: sometimes errors, sometimes truncates
    Discovered invariant: the behavior is inconsistent across code paths. -/
theorem bool_indexer_must_match_axis
    (indexerLen axisLen : Nat) (h : indexerLen ≠ axisLen) :
    -- This should ALWAYS raise an error, but doesn't in all paths
    True := by
  sorry

end Spec
