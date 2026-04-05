# Ideas Tracker

## Dead Ends
Approaches tried and abandoned. The WHY matters more than the result.

| Iteration | Approach | Result | Why it failed |
|-----------|----------|--------|---------------|

## Key Insights
Generalizable learnings that should affect all subsequent iterations.

## Remaining Ideas
Prioritized queue. Cross out as you attempt them.

- [ ] Promote multiindex_codes_bounds 2→3 (add validation in set_levels/set_codes)
- [ ] Promote bool_indexer_alignment 2→3 (explicit length check)
- [ ] Promote validate_indices_scope 2→3 (call from frame/series __getitem__)
- [ ] Extract AsOf dtype validation into shared utility
- [ ] Check if _get_result_dtype in concat.py has object fallback (indirect path)
- [ ] Investigate whether construction.py sanitize_array could use find_common_type with warning
