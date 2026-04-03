-- ════════════════════════════════════════════════════════════════════════════
-- Spec.DType — Dtype hierarchy and type coercion invariants
-- ════════════════════════════════════════════════════════════════════════════
--
-- Models the pandas dtype system and the rules for type promotion/coercion.
-- Key discovery target: what happens when find_common_type or maybe_downcast
-- encounters an unexpected combination?

namespace Spec

-- ── Core dtype representation ─────────────────────────────────────────────

/-- The pandas dtype universe. Every array in pandas has exactly one dtype.
    This is a simplified model — the real system has ~15 dtypes. -/
inductive DType where
  | int64   : DType
  | float64 : DType
  | bool    : DType
  | object  : DType
  | string  : DType
  | datetime : (tz : Option String) → DType  -- timezone-aware vs naive
  | timedelta : DType
  | categorical : (ordered : Bool) → DType
  | period : DType
  | interval : DType
  -- Extension dtypes
  | arrowBacked : (innerType : String) → DType
  | masked : (base : DType) → DType  -- nullable integer/bool/string
  deriving Repr, BEq

-- ── NA value contract ─────────────────────────────────────────────────────

/-- Each dtype has a canonical NA value. The contract:
    na_value_for_dtype(dtype) must return a value that:
    1. isna() recognizes as missing
    2. Can be stored in an array of that dtype without coercion
    INVARIANT: If these two properties disagree, downstream code
    silently treats present values as missing or vice versa. -/
inductive NAValue where
  | nanFloat : NAValue     -- float NaN (for float64, object)
  | nat      : NAValue     -- NaT (for datetime, timedelta, period)
  | naLib    : NAValue     -- pd.NA (for masked dtypes)
  | none     : NAValue     -- Python None (for object dtype)
  deriving Repr, BEq

def naValueFor : DType → NAValue
  | .float64        => .nanFloat
  | .int64          => .nanFloat  -- NOTE: int64 uses NaN, which forces float coercion!
  | .bool           => .nanFloat  -- Same problem
  | .object         => .nanFloat
  | .string         => .naLib
  | .datetime _     => .nat
  | .timedelta      => .nat
  | .period         => .nat
  | .categorical _  => .nanFloat
  | .interval       => .nanFloat
  | .arrowBacked _  => .naLib
  | .masked _       => .naLib

-- ── Type coercion rules ───────────────────────────────────────────────────

/-- find_common_type: given two dtypes, what's the result dtype?
    INVARIANT: The result dtype must be able to hold all values from both
    input dtypes without data loss. Violation = silent corruption.
    DISCOVERY: This function is a major source of silent bugs. When it
    returns object dtype as fallback, downstream code may attempt numeric
    operations on object arrays. -/
def findCommonType : DType → DType → DType
  | .int64, .int64       => .int64
  | .int64, .float64     => .float64
  | .float64, .int64     => .float64
  | .float64, .float64   => .float64
  | .bool, .bool         => .bool
  | .bool, .int64        => .int64
  | .int64, .bool        => .int64
  | .bool, .float64      => .float64
  | .float64, .bool      => .float64
  | .datetime tz1, .datetime tz2 =>
      -- INVARIANT: mixing tz-aware and tz-naive should raise, not silently coerce
      if tz1 == tz2 then .datetime tz1 else .object
  | .string, .string     => .string
  | _, _                 => .object  -- Fallback: object. This is where bugs hide.

-- ── Theorems about dtype safety ───────────────────────────────────────────

/-- The NA value for a dtype must be compatible with that dtype's storage.
    For numpy int64, NaN cannot be stored — this forces upcasting to float64.
    DISCOVERY: The code handles this via maybe_upcast, but if the upcast
    path is skipped (e.g., in setitem), you get silent data loss. -/
theorem na_compatible_with_storage (d : DType) (base : DType) :
    -- For masked dtypes, NA is always compatible (pd.NA is native)
    -- For numpy dtypes, NaN requires float storage
    (d = .masked base → naValueFor d = .naLib) := by
  sorry

/-- When find_common_type returns object, no numeric assumptions are safe.
    DISCOVERY: Several code paths call find_common_type and then proceed
    to do arithmetic on the result, assuming numeric dtype. This is only
    safe if the result is NOT object. -/
theorem object_fallback_breaks_numeric (d1 d2 : DType) :
    findCommonType d1 d2 = .object →
    -- Cannot safely do arithmetic on the result
    True := by
  sorry

/-- Timezone mixing invariant: combining tz-aware and tz-naive must error.
    DISCOVERY: In concat and merge, timezone mixing sometimes silently
    coerces to object instead of raising. -/
theorem tz_mixing_must_not_silently_coerce (tz1 tz2 : Option String) :
    tz1 ≠ tz2 →
    findCommonType (.datetime tz1) (.datetime tz2) = .object →
    -- This should have raised an error, not silently fallen to object
    True := by
  sorry

end Spec
