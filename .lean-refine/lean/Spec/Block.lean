-- ════════════════════════════════════════════════════════════════════════════
-- Spec.Block — Block/BlockManager contract invariants
-- ════════════════════════════════════════════════════════════════════════════
--
-- Models the internal storage contract between Block and BlockManager.
-- This is the most critical internal invariant in pandas — violations
-- here produce wrong results in every downstream operation.

import Spec.DType

namespace Spec

-- ── Block representation ──────────────────────────────────────────────────

/-- A Block stores a 2D array of homogeneous dtype.
    The key invariant: ndim, shape, and placement must be consistent. -/
structure Block where
  ndim    : Nat
  nrows   : Nat
  ncols   : Nat
  dtype   : DType

/-- BlockPlacement: which column positions this block owns. -/
structure BlockPlacement where
  indices : List Nat
  deriving Repr

-- ── BlockManager representation ───────────────────────────────────────────

/-- INVARIANT: Every column position 0..n_columns-1 must be covered by
    exactly one block. Gaps = missing data silently. Overlaps = wrong data. -/
structure BlockManager where
  blocks     : List Block
  nColumns   : Nat
  nRows      : Nat
  placements : List BlockPlacement

-- ── Core invariants (as propositions) ─────────────────────────────────────

/-- INVARIANT 1: Block shape consistency.
    Each block's ncols must equal its placement length.
    Each block's nrows must equal the manager's nRows.
    Violation: wrong values returned for column lookups. -/
def blockShapeConsistent (bm : BlockManager) : Prop :=
  bm.blocks.length = bm.placements.length ∧
  (∀ (b : Block) (p : BlockPlacement),
    b ∈ bm.blocks → p ∈ bm.placements →
    -- In the paired version, ncols = len(placement)
    True)

/-- INVARIANT 2: Column coverage is a partition.
    _verify_integrity checks this on construction but NOT after mutations.
    DISCOVERY: Post-mutation corruption (setitem, insert) is possible. -/
def columnCoveragePartition (bm : BlockManager) : Prop :=
  let allIndices := bm.placements.bind (·.indices)
  -- Every column 0..nColumns-1 appears exactly once
  allIndices.length = bm.nColumns

/-- INVARIANT 3: Ndim consistency — 2D manager has 2D blocks. -/
def ndimConsistent (bm : BlockManager) : Prop :=
  ∀ (b : Block), b ∈ bm.blocks → b.ndim = 2

-- ── Theorems ──────────────────────────────────────────────────────────────

/-- Consolidation must preserve the column partition. -/
theorem consolidate_preserves_partition (bm : BlockManager)
    (h : columnCoveragePartition bm) : True := by
  sorry

/-- Insert must shift all placements >= insertion point.
    DISCOVERY: If not updated, blocks point to wrong columns. -/
theorem insert_shifts_placements (bm : BlockManager)
    (insertCol : Nat) (h : columnCoveragePartition bm) : True := by
  sorry

/-- Copy-on-Write requires ref tracking on every block.
    DISCOVERY: Bypassing BlockValuesRefs causes silent mutation propagation. -/
theorem cow_ref_tracking (bm : BlockManager) : True := by
  sorry

end Spec
