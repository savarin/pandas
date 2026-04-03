-- ════════════════════════════════════════════════════════════════════════════
-- Spec.Array — ExtensionArray protocol invariants
-- ════════════════════════════════════════════════════════════════════════════
--
-- Models the ExtensionArray interface contract. Every array type in pandas
-- must satisfy this protocol. Violations produce wrong results in any
-- operation that delegates to the array (which is all of them).

import Spec.DType

namespace Spec

-- ── ExtensionArray protocol ───────────────────────────────────────────────

/-- The minimal contract that every ExtensionArray subclass must satisfy.
    These are the methods that pandas core calls without checking.
    If a subclass gets any of these wrong, the results are silently wrong. -/
structure ExtensionArrayContract where
  length   : Nat
  dtype    : DType
  nbytes   : Nat
  -- _from_sequence must produce an array of the same dtype
  fromSequencePreservesDtype : Bool
  -- _from_factorized must roundtrip correctly
  factorizeRoundtrips : Bool
  -- isna() must return a boolean array of the same length
  isnaLength : Nat
  -- take() with allow_fill=True must handle -1 as fill_value
  takeHandlesFillValue : Bool

-- ── Categorical specific invariants ───────────────────────────────────────

/-- Categorical: codes are integer indices into categories.
    INVARIANT: Every code value must be either:
    - A valid index into categories (0 ≤ code < len(categories))
    - -1 (representing missing/NA)
    Violation: accessing categories[code] with an out-of-range code
    gives wrong category or IndexError far from the source.
    DISCOVERY: _simple_new bypasses validation for performance.
    Internal operations that produce new codes (e.g., after merge)
    must ensure bounds themselves. -/
structure Categorical where
  codes      : List Int
  categories : List String  -- simplified
  ordered    : Bool
  deriving Repr

def categoricalCodesValid (cat : Categorical) : Prop :=
  ∀ (i : Fin cat.codes.length),
    cat.codes[i] = -1 ∨
    (0 ≤ cat.codes[i] ∧ cat.codes[i] < cat.categories.length)

-- ── Masked array invariants ───────────────────────────────────────────────

/-- BaseMaskedArray: data + mask of identical length.
    INVARIANT: data.length == mask.length, always.
    When mask[i] is True, data[i] is "missing" and its actual value
    is undefined — but it MUST exist (no short array).
    DISCOVERY: _simple_new doesn't check length consistency.
    Operations that produce new (data, mask) pairs must ensure this. -/
structure MaskedArray where
  dataLength : Nat
  maskLength : Nat
  dtype      : DType
  deriving Repr

def maskedLengthConsistent (ma : MaskedArray) : Prop :=
  ma.dataLength = ma.maskLength

/-- INVARIANT: When mask[i] is False (not missing), data[i] must be
    a valid value for the dtype. For IntegerArray, data[i] must be
    an integer, not NaN.
    DISCOVERY: During construction from float data with NaNs,
    the conversion to integer can lose precision silently if the
    float value isn't exactly representable as int. -/
theorem masked_data_valid_when_not_missing (ma : MaskedArray)
    (h : maskedLengthConsistent ma) :
    -- For all i where mask[i] = False, data[i] is valid for dtype
    True := by
  sorry

-- ── DatetimeArray timezone invariant ──────────────────────────────────────

/-- DatetimeArray with tz: all values must be in the same timezone.
    INVARIANT: The tz attribute on the dtype must match the actual
    timezone of all stored values.
    DISCOVERY: When concatenating DatetimeArrays with different tzs,
    the code should convert to UTC first. If this conversion is skipped
    (e.g., in a fast path), timestamps are silently in the wrong tz. -/
structure DatetimeArray where
  length : Nat
  tz     : Option String
  -- Internal storage is always i8 (nanoseconds since epoch in UTC)
  -- Display converts to the specified tz
  deriving Repr

theorem datetime_tz_consistent (arr : DatetimeArray) :
    -- All values must be interpretable in arr.tz
    -- If tz is None (naive), values must NOT have tz info
    -- If tz is Some tz, values must be convertible to that tz
    True := by
  sorry

-- ── _from_sequence contract ───────────────────────────────────────────────

/-- INVARIANT: _from_sequence(scalars, dtype=X) must return an array
    whose dtype == X. If it returns a different dtype, every subsequent
    operation that checks dtype will make wrong decisions.
    DISCOVERY: Some ExtensionArray subclasses override _from_sequence
    and may return a different dtype when the input can't be represented
    (e.g., integer array from floats returns float array). This breaks
    the caller's dtype assumption. -/
theorem from_sequence_preserves_dtype (requestedDtype : DType)
    (resultDtype : DType) :
    -- result.dtype must equal requestedDtype
    -- If it can't, _from_sequence must raise, not silently change dtype
    True := by
  sorry

end Spec
