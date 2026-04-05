"""IES evaluation harness for pandas.

Read-only. Examines source code and computes Invariant Enforcement Score.

Usage:
    python3 prepare.py
"""
from pathlib import Path
import ast
import re

REPO = Path("/Users/savarin/Development/python/refine/pandas/pandas")
CAST = REPO / "core" / "dtypes" / "cast.py"
MISSING = REPO / "core" / "dtypes" / "missing.py"
MERGE = REPO / "core" / "reshape" / "merge.py"
MANAGERS = REPO / "core" / "internals" / "managers.py"
MULTI = REPO / "core" / "indexes" / "multi.py"
CONCAT = REPO / "core" / "dtypes" / "concat.py"
INDEX_BASE = REPO / "core" / "indexes" / "base.py"
INDEXING = REPO / "core" / "indexing.py"
INDEXERS_UTILS = REPO / "core" / "indexers" / "utils.py"


# ── AST helpers ────────────────────────────────────────────────────────

def _is_stub(func: ast.FunctionDef) -> bool:
    """Check if a function is an @overload stub (body is just ... or pass)."""
    body = func.body
    # Skip docstrings
    stmts = [s for s in body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
    if len(stmts) == 1:
        s = stmts[0]
        if isinstance(s, ast.Pass):
            return True
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is ...:
            return True
    return False


def _extract_function(tree: ast.Module, name: str) -> ast.FunctionDef | None:
    """Find a function by name, skipping @overload stubs. Returns the real implementation."""
    candidates = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            candidates.append(node)
    # Return the last non-stub, or last overall
    for c in reversed(candidates):
        if not _is_stub(c):
            return c
    return candidates[-1] if candidates else None


def _extract_method(tree: ast.Module, class_name: str, method_name: str) -> ast.FunctionDef | None:
    """Find a method within a specific class, skipping stubs."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            candidates = []
            for item in ast.walk(node):
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == method_name:
                    candidates.append(item)
            for c in reversed(candidates):
                if not _is_stub(c):
                    return c
            return candidates[-1] if candidates else None
    return None


def _get_body_source(content: str, node: ast.AST) -> str:
    """Extract source text for an AST node."""
    segment = ast.get_source_segment(content, node)
    return segment if segment else ""


# ── Check functions ────────────────────────────────────────────────────

def check_01_numeric_downcast_lossless() -> tuple[int, str]:
    """Numeric downcast in maybe_downcast_numeric uses approximate comparison.

    Invariant: downcasting float→int must use exact equality, not allclose.
    File: core/dtypes/cast.py, function maybe_downcast_numeric
    """
    content = CAST.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "maybe_downcast_numeric")
    if not func:
        return 0, "maybe_downcast_numeric not found"
    body = _get_body_source(content, func)

    # Score 3: uses exact comparison (np.array_equal) AND no allclose
    if re.search(r"np\.array_equal\s*\(", body) and not re.search(r"np\.allclose\s*\(", body):
        return 3, "uses exact np.array_equal comparison, no approximate allclose"

    # Score 2: uses allclose with rtol=0 (approximate but strict tolerance)
    if re.search(r"np\.allclose\s*\(.*rtol\s*=\s*0", body):
        return 2, "uses np.allclose with rtol=0 — approximate comparison"

    # Score 1: has some comparison but not allclose or array_equal
    if re.search(r"==|np\.equal|array_equal", body):
        return 1, "has equality check but not via allclose or array_equal"

    return 0, "no equality check in downcast path"


def check_02_extension_can_hold() -> tuple[int, str]:
    """can_hold_element returns True without validation for unknown ExtensionDtypes.

    Invariant: every code path in can_hold_element must validate the element.
    File: core/dtypes/cast.py, function can_hold_element
    """
    content = CAST.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "can_hold_element")
    if not func:
        return 0, "can_hold_element not found"
    body = _get_body_source(content, func)

    # Score 3: no bare "return True" — all branches have validation
    bare_returns = re.findall(r"^\s+return True\s*$", body, re.MULTILINE)
    validated_returns = len(re.findall(r"_validate_setitem_value|_maybe_convert_setitem_value|_can_hold_element", body))

    if not re.search(r"#.*technically incorrect", body) and len(bare_returns) == 0:
        return 3, "all extension dtype paths validate before returning True"

    # Score 2: explicit try/except or isinstance check before every return True
    # Count returns preceded by validation vs bare returns
    if validated_returns >= 3 and len(bare_returns) <= 1:
        # Has validation for most paths but still one unguarded
        if re.search(r"try:.*_validate_setitem_value.*return True", body, re.DOTALL):
            return 2, f"validates {validated_returns} paths but {len(bare_returns)} bare return(s)"

    # Score 1: comment acknowledges the gap ("technically incorrect")
    if re.search(r"technically incorrect", body):
        return 1, "comment acknowledges unvalidated extension path"

    # Score 0: bare return True with no acknowledgment
    if bare_returns:
        return 0, "returns True without validation for unknown extension dtypes"

    return 0, "unknown enforcement pattern in can_hold_element"


def check_03_common_type_object_fallback() -> tuple[int, str]:
    """find_common_type silently falls back to object dtype.

    Invariant: object-dtype fallback should be explicit, not silent.
    File: core/dtypes/cast.py, function find_common_type
    """
    content = CAST.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "find_common_type")
    if not func:
        return 0, "find_common_type not found"
    body = _get_body_source(content, func)

    # Score 3: raises TypeError instead of falling to object, or returns
    # a typed result that makes object-fallback opt-in
    if re.search(r"raise\s+TypeError.*(?:common|compatible|fallback)", body):
        return 3, "raises TypeError on incompatible types instead of object fallback"

    # Score 2: issues warning before object fallback
    if re.search(r"(?:warnings\.warn|warn)\s*\(.*object", body):
        return 2, "warns before object dtype fallback"

    # Score 1: returns object silently but function is otherwise structured
    if re.search(r'np\.dtype\s*\(\s*["\']object["\']\s*\)', body):
        return 1, "silently returns object dtype as fallback"

    return 0, "no object fallback handling found"


def check_04_merge_key_dtype_check() -> tuple[int, str]:
    """Base _MergeOperation._maybe_require_matching_dtypes is pass.

    Invariant: merge key dtypes should be validated for all merge kinds.
    File: core/reshape/merge.py, class _MergeOperation
    """
    content = MERGE.read_text()
    tree = ast.parse(content)
    method = _extract_method(tree, "_MergeOperation", "_maybe_require_matching_dtypes")
    if not method:
        return 0, "_maybe_require_matching_dtypes not found in _MergeOperation"
    body = _get_body_source(content, method)

    # Score 3: validates dtype match like _AsOfMerge (raises MergeError)
    if re.search(r"raise\s+MergeError", body):
        return 3, "base class validates key dtypes and raises MergeError"

    # Score 2: explicit dtype comparison with warning
    if re.search(r"(?:left|lk)\.dtype\s*!=\s*(?:right|rk)\.dtype", body):
        if re.search(r"(?:warn|Warning)", body):
            return 2, "checks key dtype mismatch and warns"
        return 2, "checks key dtype mismatch"

    # Score 1: has a comment about needing validation
    if re.search(r"#.*(?:TODO|FIXME|overrid|match)", body):
        return 1, "comment acknowledges missing validation"

    # Score 0: just pass (no validation)
    # Check if the method body is essentially just `pass`
    stmts = [n for n in ast.walk(method) if isinstance(n, ast.Pass)]
    if stmts:
        # Check that the only non-docstring statement is Pass
        body_stmts = method.body
        non_doc = [s for s in body_stmts if not (isinstance(s, ast.Expr) and isinstance(s.value, (ast.Constant, ast.Str)))]
        if len(non_doc) == 1 and isinstance(non_doc[0], ast.Pass):
            return 0, "method body is just 'pass' — no dtype validation"

    return 0, "no meaningful validation in _maybe_require_matching_dtypes"


def check_05_na_value_consistency() -> tuple[int, str]:
    """na_value_for_dtype has a bare `return np.nan` fallback.

    Invariant: every dtype kind should have an explicit NA value mapping,
    no bare fallback.
    File: core/dtypes/missing.py, function na_value_for_dtype
    """
    content = MISSING.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "na_value_for_dtype")
    if not func:
        return 0, "na_value_for_dtype not found"
    body = _get_body_source(content, func)

    # Count explicit dtype-kind branches
    branches = len(re.findall(r"(?:isinstance|dtype\.kind|is_\w+_dtype)", body))

    # Score 3: exhaustive match on all dtype kinds, no bare fallback
    has_bare_fallback = body.rstrip().endswith("return np.nan") or re.search(
        r"\n\s+return np\.nan\s*$", body
    )
    if branches >= 5 and not has_bare_fallback:
        return 3, "exhaustive dtype-kind matching with no bare np.nan fallback"

    # Score 2: explicit branches for most dtype kinds + guarded fallback
    if branches >= 5 and re.search(r"raise\s+(?:TypeError|ValueError).*(?:unsupported|unknown)", body):
        return 2, "handles most dtypes with error on unrecognized kinds"

    # Score 1: has branches but falls through to bare np.nan
    if branches >= 3 and has_bare_fallback:
        return 1, f"handles {branches} dtype kinds but bare np.nan fallback remains"

    return 0, "minimal or no dtype-kind branching"


def check_06_block_partition_verify() -> tuple[int, str]:
    """Internal callers of from_blocks bypass verify_integrity.

    Invariant: BlockManager integrity should be verified on all construction paths.
    File: core/internals/managers.py
    """
    content = MANAGERS.read_text()

    # Count verify_integrity=False (keyword arg in calls, not parameter defaults)
    # Match calls like BlockManager(..., verify_integrity=False) but not
    # parameter declarations like (verify_integrity: bool = False)
    bypass_count = len(re.findall(r"verify_integrity\s*=\s*False(?!\s*\))", content))
    # Count explicit verify_integrity=True calls and parameter defaults
    verify_patterns = len(re.findall(r"verify_integrity[^=]*=\s*True", content))

    tree = ast.parse(content)
    has_verify = _extract_method(tree, "BlockManager", "_verify_integrity") is not None

    # Check if __init__ calls _verify_integrity
    init_method = _extract_method(tree, "BlockManager", "__init__")
    init_calls_verify = False
    if init_method:
        init_body = _get_body_source(content, init_method)
        init_calls_verify = bool(re.search(r"self\._verify_integrity\(\)", init_body))

    # Score 3: all construction paths verify (no False bypasses except
    # the trivial self-copy pattern)
    if bypass_count <= 1 and has_verify and init_calls_verify:
        return 3, "all construction paths verify integrity"

    # Score 2: _verify_integrity exists and is called from __init__
    if has_verify and init_calls_verify:
        return 2, f"_verify_integrity called from __init__; {bypass_count} bypass path(s) via from_blocks"

    # Score 1: _verify_integrity exists but not called from __init__
    if has_verify:
        return 1, "_verify_integrity exists but not called on construction"

    return 0, "no integrity verification mechanism"


def check_07_multiindex_codes_bounds() -> tuple[int, str]:
    """MultiIndex codes validated at construction but not after mutations.

    Invariant: codes must always be in [-1, len(level)) range.
    File: core/indexes/multi.py
    """
    content = MULTI.read_text()
    tree = ast.parse(content)

    # Check ValidatedCodes class
    validated_codes_cls = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "ValidatedCodes":
            validated_codes_cls = node
            break

    has_construction_check = validated_codes_cls is not None

    # Check set_levels/set_codes for re-validation
    set_levels = _extract_method(tree, "MultiIndex", "set_levels")
    set_codes = _extract_method(tree, "MultiIndex", "set_codes")

    mutation_validated = False
    for method in [set_levels, set_codes]:
        if method:
            method_body = _get_body_source(content, method)
            if re.search(r"ValidatedCodes|_validate_codes|_verify_integrity", method_body):
                mutation_validated = True

    # Score 3: validation on both construction AND mutation
    if has_construction_check and mutation_validated:
        return 3, "codes validated at construction and on set_levels/set_codes mutation"

    # Score 2: validation at construction only
    if has_construction_check:
        return 2, "ValidatedCodes checks bounds at construction, not on mutation"

    # Score 1: documented but not enforced
    validate_codes = _extract_method(tree, "MultiIndex", "_validate_codes")
    if validate_codes:
        return 1, "_validate_codes exists but not called via ValidatedCodes"

    return 0, "no codes bounds validation"


def check_08_concat_dtype_promotion() -> tuple[int, str]:
    """concat_compat silently promotes incompatible dtypes to object.

    Invariant: object-dtype promotion during concat should be explicit.
    File: core/dtypes/concat.py, function concat_compat
    """
    content = CONCAT.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "concat_compat")
    if not func:
        return 0, "concat_compat not found"
    body = _get_body_source(content, func)

    # Score 3: raises or requires explicit opt-in for object promotion
    if re.search(r"raise\s+(?:TypeError|ValueError).*(?:incompatible|mixed|object)", body):
        return 3, "raises on incompatible dtypes instead of silent object promotion"

    # Score 2: warns before promoting to object
    if re.search(r"(?:warnings\.warn|warn)\s*\(.*(?:object|promot|mixed)", body):
        return 2, "warns before object dtype promotion"

    # Score 1: has object fallback without warning
    if re.search(r'(?:object|np\.dtype\(["\x27]object["\x27]\)|result_type.*object)', body):
        return 1, "silently promotes to object dtype on incompatible types"

    # Check for any type negotiation at all
    if re.search(r"find_common_type|_get_common_dtype|result_type", body):
        return 1, "has type negotiation but may fall through to object"

    return 0, "no dtype negotiation in concat path"


def check_09_get_loc_bounds_check() -> tuple[int, str]:
    """get_loc returns int/slice/mask without bounds verification.

    Invariant: returned location must be within axis bounds.
    File: core/indexes/base.py, method Index.get_loc
    """
    content = INDEX_BASE.read_text()
    tree = ast.parse(content)
    method = _extract_method(tree, "Index", "get_loc")
    if not method:
        return 0, "get_loc not found in Index"
    body = _get_body_source(content, method)

    # Score 3: bounded return type or explicit bounds assertion
    if re.search(r"assert\s+.*<\s*(?:len|self\._len|self\.size)", body):
        return 3, "asserts returned location is within axis bounds"
    if re.search(r"BoundedLoc|BoundedSlice", body):
        return 3, "returns bounded location type"

    # Score 2: explicit bounds check before return
    if re.search(r"if\s+.*(?:>=\s*len|>\s*self\.size|out.of.bound)", body):
        return 2, "checks bounds before returning location"

    # Score 1: relies on engine to return valid results (documented but unchecked)
    if re.search(r"self\._engine\.get_loc", body):
        return 1, "delegates to C engine without bounds verification"

    return 0, "no bounds checking on returned location"


def check_10_bool_indexer_alignment() -> tuple[int, str]:
    """Boolean indexer length not always validated against axis.

    Invariant: boolean indexer must match axis length in all code paths.
    File: core/indexing.py, function check_bool_indexer
    """
    content = INDEXING.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "check_bool_indexer")
    if not func:
        return 0, "check_bool_indexer not found"
    body = _get_body_source(content, func)

    # Detect check_array_indexer which validates length
    delegates_to_array_indexer = bool(re.search(r"check_array_indexer\s*\(", body))

    # Score 3: explicit length check AND delegates to check_array_indexer,
    # AND is called by all indexing paths
    has_length_check = bool(re.search(r"len\s*\(\s*(?:key|result|indexer)\s*\)\s*(?:!=|==)\s*len\s*\(\s*(?:index|ax)", body))
    loc_class_calls = re.findall(r"check_bool_indexer", content)
    if has_length_check and delegates_to_array_indexer and len(loc_class_calls) >= 3:
        return 3, "explicit length check + check_array_indexer, called from all entry points"

    # Score 2: delegates length validation to check_array_indexer
    if delegates_to_array_indexer:
        return 2, "delegates length validation to check_array_indexer"

    # Score 1: function exists and does some validation (alignment, error handling)
    if re.search(r"raise\s+(?:ValueError|IndexingError)", body):
        return 1, "check_bool_indexer exists with error handling but no length check"

    # Check for reindex/alignment logic
    if re.search(r"reindex|align", body):
        return 1, "handles alignment via reindex but no explicit length validation"

    return 0, "no boolean indexer length validation"


def check_11_validate_indices_scope() -> tuple[int, str]:
    """validate_indices exists but may not be called in all index access paths.

    Invariant: positional indices should be validated against axis length.
    File: core/indexers/utils.py, function validate_indices
    """
    content = INDEXERS_UTILS.read_text()
    tree = ast.parse(content)
    func = _extract_function(tree, "validate_indices")
    if not func:
        return 0, "validate_indices not found"
    body = _get_body_source(content, func)

    # Check what validation it performs
    has_bounds_check = bool(re.search(r"(?:>=\s*n\b|<\s*-n\b|out.of.bound)", body))
    has_raise = bool(re.search(r"raise\s+(?:IndexError|ValueError)", body))

    # Now check how widely it's called across the codebase
    # Read the indexing module to see if validate_indices is used
    indexing_content = INDEXING.read_text()
    indexing_calls = len(re.findall(r"\bvalidate_indices\b", indexing_content))

    # Check core/frame.py and core/series.py for calls
    frame_content = (REPO / "core" / "frame.py").read_text()
    series_content = (REPO / "core" / "series.py").read_text()
    frame_calls = len(re.findall(r"\bvalidate_indices\b", frame_content))
    series_calls = len(re.findall(r"\bvalidate_indices\b", series_content))
    total_consumer_calls = indexing_calls + frame_calls + series_calls

    # Score 3: validates bounds AND is called by all major consumers
    if has_bounds_check and has_raise and total_consumer_calls >= 3:
        return 3, f"validates bounds with raise, called by {total_consumer_calls} consumer modules"

    # Score 2: validates bounds with raise
    if has_bounds_check and has_raise:
        return 2, f"validates bounds and raises, but only {total_consumer_calls} consumer call(s)"

    # Score 1: exists but weak validation
    if has_bounds_check or has_raise:
        return 1, "has some bounds checking but incomplete"

    return 0, "validate_indices exists but no bounds checking"


def check_12_merge_coerce_silent() -> tuple[int, str]:
    """_maybe_coerce_merge_keys silently coerces mismatched key dtypes.

    Invariant: key dtype coercion should be explicit or raise on incompatible.
    File: core/reshape/merge.py, method _MergeOperation._maybe_coerce_merge_keys
    """
    content = MERGE.read_text()
    tree = ast.parse(content)
    method = _extract_method(tree, "_MergeOperation", "_maybe_coerce_merge_keys")
    if not method:
        return 0, "_maybe_coerce_merge_keys not found"
    body = _get_body_source(content, method)

    # Score 3: raises on incompatible key dtypes or requires explicit coercion
    if re.search(r"raise\s+(?:MergeError|TypeError|ValueError).*(?:incompatible|coer|mismatch)", body):
        return 3, "raises on incompatible key dtypes"

    # Score 2: warns before coercing
    if re.search(r"(?:warnings\.warn|warn)\s*\(.*(?:coer|dtype|mismatch)", body):
        return 2, "warns before silent key dtype coercion"

    # Score 1: coerces with comments/documentation but no warning
    has_coercion = bool(re.search(r"astype|find_common_type|_get_merge_keys", body))
    has_comment = bool(re.search(r"#.*(?:coer|convert|cast|dtype)", body))
    if has_coercion and has_comment:
        return 1, "coerces key dtypes with comments but no user-facing warning"

    if has_coercion:
        return 1, "silently coerces key dtypes"

    return 0, "no dtype coercion handling"


# ── Harness ────────────────────────────────────────────────────────────

INVARIANTS = [
    ("numeric_downcast_lossless", check_01_numeric_downcast_lossless),
    ("extension_can_hold", check_02_extension_can_hold),
    ("common_type_object_fallback", check_03_common_type_object_fallback),
    ("merge_key_dtype_check", check_04_merge_key_dtype_check),
    ("na_value_consistency", check_05_na_value_consistency),
    ("block_partition_verify", check_06_block_partition_verify),
    ("multiindex_codes_bounds", check_07_multiindex_codes_bounds),
    ("concat_dtype_promotion", check_08_concat_dtype_promotion),
    ("get_loc_bounds_check", check_09_get_loc_bounds_check),
    ("bool_indexer_alignment", check_10_bool_indexer_alignment),
    ("validate_indices_scope", check_11_validate_indices_scope),
    ("merge_coerce_silent", check_12_merge_coerce_silent),
]

LEVEL_NAMES = {3: "structural", 2: "validated", 1: "convention", 0: "unguarded"}


def main() -> None:
    results = []
    for name, check_fn in INVARIANTS:
        score, explanation = check_fn()
        results.append((name, score, explanation))

    print("=" * 90)
    print(f"{'Invariant':<30} {'Score':<6} {'Level':<12} Explanation")
    print("-" * 90)
    for name, score, explanation in results:
        level = LEVEL_NAMES[score]
        print(f"{name:<30} {score:<6} {level:<12} {explanation}")
    print("=" * 90)

    scores = [r[1] for r in results]
    n = len(scores)
    total = sum(scores)
    ies = total / (3 * n) if n > 0 else 0

    print()
    print(f"ies_score: {ies:.4f}")
    print(f"ies_numerator: {total}")
    print(f"ies_denominator: {3 * n}")
    print(f"invariant_count: {n}")
    print(f"structural_count: {sum(1 for s in scores if s == 3)}")
    print(f"validated_count: {sum(1 for s in scores if s == 2)}")
    print(f"convention_count: {sum(1 for s in scores if s == 1)}")
    print(f"unguarded_count: {sum(1 for s in scores if s == 0)}")


if __name__ == "__main__":
    main()
