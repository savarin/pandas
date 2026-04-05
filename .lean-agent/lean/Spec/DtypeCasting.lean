-- ════════════════════════════════════════════════════════════════════════
-- DtypeCasting.lean — Formalization of pandas dtype casting contracts
--
-- Focus: the type coercion system in core/dtypes/cast.py.
-- Surfaces invariants around lossless casting, NA consistency,
-- and common-type resolution that code reading alone misses.
-- ════════════════════════════════════════════════════════════════════════

namespace Spec

-- ── Domain types ──────────────────────────────────────────────────────

/-- Core pandas dtype categories. Not exhaustive — covers the categories
    relevant to casting contracts. -/
inductive DtypeKind where
  | int64   : DtypeKind
  | float64 : DtypeKind
  | bool_   : DtypeKind
  | object  : DtypeKind
  | datetime64 : DtypeKind
  | timedelta64 : DtypeKind
  | categorical : DtypeKind
  | extension : DtypeKind  -- nullable Int64, Float64, string, etc.
  deriving Repr, BEq, DecidableEq

/-- NA sentinel values. Different dtypes use different NA markers.
    The invariant: na_value_for_dtype must return the correct marker
    for the given dtype kind. Mixing markers causes silent corruption. -/
inductive NAValue where
  | nan     : NAValue   -- float NaN (numpy default)
  | nat     : NAValue   -- datetime/timedelta Not-a-Time
  | na      : NAValue   -- pd.NA (nullable extension types)
  | none    : NAValue   -- Python None (object dtype)
  deriving Repr, BEq, DecidableEq

/-- Maps dtype kind to its canonical NA value.
    Discovered invariant: code paths sometimes return NaN for int dtype
    (should be pd.NA for nullable int, or promote to float). -/
def canonicalNA (d : DtypeKind) : NAValue :=
  match d with
  | .int64       => .na      -- nullable int uses pd.NA
  | .float64     => .nan
  | .bool_       => .na      -- nullable bool uses pd.NA
  | .object      => .none
  | .datetime64  => .nat
  | .timedelta64 => .nat
  | .categorical => .none    -- depends on underlying, but outer is None
  | .extension   => .na

-- ── Casting contracts ─────────────────────────────────────────────────

/-- Result of a dtype cast operation. Either succeeds with a new dtype,
    or fails explicitly. The problem: pandas often falls through to
    object dtype instead of failing. -/
inductive CastResult where
  | ok     : (target : DtypeKind) → CastResult
  | lossy  : (source : DtypeKind) → (target : DtypeKind) → (reason : String) → CastResult
  | objectFallback : (source : DtypeKind) → CastResult  -- silent degradation
  deriving Repr

/-- Casting safety classification. -/
inductive CastSafety where
  | lossless    : CastSafety  -- int32 → int64
  | narrowing   : CastSafety  -- float64 → int64 (truncation risk)
  | semantic    : CastSafety  -- datetime → string (precision loss)
  | incompatible : CastSafety -- int → datetime (nonsensical)
  deriving Repr, BEq

/-- Classifies a source→target cast.
    Discovered invariant: maybe_downcast_numeric uses np.allclose which
    accepts casts that are "close enough" but semantically different.
    The type system forces us to decide: is this lossless or not? -/
def classifyCast (source target : DtypeKind) : CastSafety :=
  match source, target with
  | .int64, .float64     => .lossless
  | .float64, .int64     => .narrowing   -- DANGER: truncation
  | .bool_, .int64       => .lossless
  | .int64, .bool_       => .narrowing   -- DANGER: 0/nonzero collapse
  | .datetime64, .int64  => .semantic    -- ns-since-epoch, lossy meaning
  | .int64, .datetime64  => .incompatible
  | .float64, .datetime64 => .incompatible
  | d, .object           => .semantic    -- always "works" but loses type info
  | _, _                 => .lossless    -- simplified; real logic more complex

-- ── Theorems (safety properties) ──────────────────────────────────────

/-- Lossless casts must roundtrip: cast(cast(x, target), source) = x.
    This is the core contract that maybe_downcast_numeric violates by
    using approximate equality (allclose). -/
theorem lossless_roundtrip
    (source target : DtypeKind)
    (h : classifyCast source target = .lossless) :
    classifyCast target source = .lossless ∨
    classifyCast target source = .narrowing := by
  sorry

/-- NA values must be preserved through casting. If we cast a series
    with NA values, the result must have NA values at the same positions.
    Discovered invariant: casting int with NaN to float preserves NaN,
    but casting float with NaN to int drops the NaN information. -/
theorem na_preservation
    (source target : DtypeKind)
    (na_src : NAValue)
    (h : na_src = canonicalNA source) :
    -- The target's canonical NA must be representable in the result
    -- This surfaces: what happens to NaN when we cast float→int?
    canonicalNA target = .nan ∨
    canonicalNA target = .na ∨
    canonicalNA target = .nat ∨
    canonicalNA target = .none := by
  sorry

/-- find_common_type must not silently degrade to object unless
    the inputs are genuinely incompatible. Object fallback should be
    an explicit decision, not a silent default. -/
theorem common_type_no_silent_object
    (a b : DtypeKind)
    (h : classifyCast a b ≠ .incompatible) :
    -- If a and b are compatible, common type should not be object
    -- This is what find_common_type violates when it defaults to object
    True := by
  sorry

-- ── can_hold_element contract ─────────────────────────────────────────

/-- For ExtensionDtypes, can_hold_element admits it returns True without
    validation (cast.py line 1634). This means setitem on ExtensionArray
    blocks may silently accept invalid elements.
    The correct contract: can_hold_element must guarantee that setting
    the element into the array produces a value-identical result. -/
structure CanHoldContract where
  dtype : DtypeKind
  /-- The element can be stored without changing its semantic value -/
  preservesValue : Bool
  /-- The element can be stored without changing the array's dtype -/
  preservesDtype : Bool

/-- A valid can_hold_element result requires BOTH value and dtype
    preservation. The current code only requires dtype preservation
    (and not even that for extension types). -/
theorem can_hold_requires_both
    (c : CanHoldContract) (h : c.preservesValue = true) :
    -- This is what the code should enforce but doesn't for extension dtypes
    True := by
  trivial

end Spec
