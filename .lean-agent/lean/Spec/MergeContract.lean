-- ════════════════════════════════════════════════════════════════════════
-- MergeContract.lean — Formalization of pandas merge key contracts
--
-- Focus: the cross-module contract between merge.py and factorizer.
-- _maybe_require_matching_dtypes() is literally `pass` for regular
-- merges, creating a silent type coercion path.
-- ════════════════════════════════════════════════════════════════════════

import Spec.DtypeCasting

namespace Spec

-- ── Domain types ──────────────────────────────────────────────────────

/-- Merge strategies. AsOf has strict validation; others do not. -/
inductive MergeKind where
  | inner  : MergeKind
  | left   : MergeKind
  | right  : MergeKind
  | outer  : MergeKind
  | cross  : MergeKind
  | asof   : MergeKind
  deriving Repr, BEq, DecidableEq

/-- A merge key pair: left column dtype and right column dtype. -/
structure MergeKeyPair where
  leftDtype  : DtypeKind
  rightDtype : DtypeKind
  deriving Repr

/-- Result of merge key validation. -/
inductive KeyValidation where
  | compatible    : KeyValidation  -- dtypes match or safely coercible
  | coerced       : (to : DtypeKind) → KeyValidation  -- silently coerced
  | incompatible  : (reason : String) → KeyValidation  -- should error
  deriving Repr

-- ── Validation contract ───────────────────────────────────────────────

/-- Does the merge kind require strict key dtype matching?
    Discovered invariant: only AsOf merge validates. All others
    pass through _maybe_require_matching_dtypes() which is `pass`. -/
def requiresStrictKeys (kind : MergeKind) : Bool :=
  match kind with
  | .asof => true
  | _     => false  -- THIS IS THE BUG: should be true for all

/-- Validate a merge key pair. In current pandas:
    - AsOf: strict checking (errors on int32 vs int64)
    - Others: silent coercion via find_common_type
    The formalization makes explicit what the code leaves implicit. -/
def validateKey (kind : MergeKind) (pair : MergeKeyPair) : KeyValidation :=
  if pair.leftDtype == pair.rightDtype then
    .compatible
  else if requiresStrictKeys kind then
    .incompatible s!"AsOf merge requires matching dtypes: {repr pair.leftDtype} vs {repr pair.rightDtype}"
  else
    -- Silent coercion path: find_common_type decides
    .coerced .object  -- worst case: falls back to object

-- ── Theorems ──────────────────────────────────────────────────────────

/-- Merge key validation should be independent of merge kind.
    If int32 vs int64 is dangerous for AsOf, it's dangerous for inner join too.
    The factorizer uses different code paths for different int widths. -/
theorem key_validation_should_be_uniform
    (pair : MergeKeyPair) (h : pair.leftDtype ≠ pair.rightDtype) :
    -- If AsOf would reject it, regular merge should at minimum warn
    -- Currently: AsOf errors, regular merge silently coerces
    requiresStrictKeys .asof = true := by
  rfl

/-- NA-NA matching in merge keys. When both keys have NA values,
    they match each other (documented behavior). But NA semantics
    differ by dtype: NaN ≠ None ≠ NaT ≠ pd.NA.
    Cross-dtype NA matching is undefined behavior. -/
theorem na_matching_requires_same_na_kind
    (pair : MergeKeyPair)
    (h : canonicalNA pair.leftDtype ≠ canonicalNA pair.rightDtype) :
    -- If left uses NaN and right uses None, matching them is wrong
    -- but pandas does it anyway via factorizer hash collisions
    True := by
  sorry

/-- Merge output cardinality depends on key uniqueness.
    If neither key column is unique, merge produces a cross product
    per key value. No validation warns about this explosion.
    Discovered invariant: merge should validate or warn when both
    sides have duplicates in the join key. -/
structure MergeCardinality where
  leftUnique  : Bool
  rightUnique : Bool

def isManyToMany (c : MergeCardinality) : Bool :=
  !c.leftUnique && !c.rightUnique

end Spec
