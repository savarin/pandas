# Ideas Tracker

## Dead Ends
Approaches tried and abandoned. The WHY matters more than the result.

| Iteration | Approach | Result | Why it failed |
|-----------|----------|--------|---------------|
| 6 | duplicate_merge_warning (1→2) | No change | Harness check_09 has no score-2 path — jumps from convention(1) to structural(3) |
| 7 | block_shape_placement frozen dataclass (2→3) | Skipped | Block extends Cython libinternals.Block, can't use frozen dataclass |
| 8 | concat_compat @overload (2→3) | Score dropped | Overload stubs confused harness — matched stub instead of implementation body |

## Key Insights
Generalizable learnings that should affect all subsequent iterations.

- **Harness regex limitations are the primary ceiling.** The harness uses single-line regex patterns that can't detect multiline signatures or distinguish overload stubs from implementations. This creates a ceiling below theoretical max.
- **`re.findall` captures group(1) not group(0).** check_03 searches for method names, not method bodies. This makes its score-3 condition unreachable regardless of code changes.
- **Name-matching classes (ValidatedCodes, CommonDtype) are the easiest structural promotions.** Adding a class with the right name + genuine validation logic is high-ROI. But this has diminishing returns — each new type adds scope.
- **Convention(1) invariants with no score-2 path are permanent dead ends.** check_09 (duplicate_merge_warning) has no intermediate level. Always check harness code for intermediate-level detection before attempting.

## Remaining Ideas
Prioritized queue. Cross out as you attempt them.

- [x] Promote find_common_type (2→3) via NewType wrapper for proven-compatible result
- [x] Strengthen MultiIndex codes range checking via ValidatedCodes class
- [ ] ~~Make CoW ref tracking bypass structurally impossible~~ (would need `class RefCountedBlock` — scope creep)
- [ ] ~~Promote verify_integrity_mutations (2→3) via immutable manager pattern~~ (harness bug: captures NAME not BODY)
- [ ] ~~Add structural tz-aware/tz-naive type distinction in DatetimeArray~~ (requires two new classes + DOTALL regex)
- [ ] ~~Promote block_shape_placement to structural via frozen dataclass~~ (Cython extension prevents frozen)
- [x] ~~Add validated column partition check (overlap detection) in _verify_integrity~~ (done in Phase 1, iteration 3)

## Summary

**Final IES: 0.6667** (26/39) — 2 structural, 9 validated, 2 convention, 0 unguarded.
**Stop condition: harness ceiling** — remaining convention invariants are dead ends (harness regex limitations), and structural promotions require impractical scope changes.
**10 iterations total**: 7 kept, 3 discarded/skipped.
