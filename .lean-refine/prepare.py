"""IES evaluation harness for pandas.

Read-only. Examines source code and computes Invariant Enforcement Score.

Usage:
    python3 prepare.py
"""
from pathlib import Path
import ast
import re

REPO = Path("/Users/savarin/Development/python/refine/pandas")
SRC = REPO / "pandas"
CORE = SRC / "core"
INTERNALS = CORE / "internals"
DTYPES = CORE / "dtypes"
ARRAYS = CORE / "arrays"


# ── Check functions ──────────────────────────────────────────────────────


def check_01_block_shape_placement_consistency() -> tuple[int, str]:
    """Block.ncols must equal len(mgr_locs) and nrows must match manager.
    Checked in _verify_integrity and new_block_2d."""
    managers_content = (INTERNALS / "managers.py").read_text()
    blocks_content = (INTERNALS / "blocks.py").read_text()

    # Structural (3): Block uses a type/validator that makes shape mismatch impossible
    # Look for a frozen dataclass or __init_subclass__ enforcement
    if re.search(r'class\s+Block\(.*frozen=True', blocks_content, re.DOTALL):
        return (3, "Block uses frozen dataclass preventing shape mutation")

    # Validated (2): _verify_integrity checks shape consistency at construction
    verify_match = re.search(
        r'def\s+_verify_integrity\(self\).*?(?=\n    def\s|\nclass\s|\Z)',
        managers_content, re.DOTALL
    )
    if verify_match:
        body = verify_match.group(0)
        if re.search(r'block\.shape\[1:\]\s*!=\s*mgr_shape\[1:\]', body):
            return (2, "_verify_integrity checks block.shape[1:] == mgr_shape[1:]")

    # Convention (1): comments or docstrings mention shape consistency
    if re.search(r'shape.*consisten|ndim.*must.*equal', managers_content, re.IGNORECASE):
        return (1, "Shape consistency mentioned in comments but not enforced")

    return (0, "No block shape validation found")


def check_02_column_coverage_partition() -> tuple[int, str]:
    """Every column 0..n-1 must be in exactly one block's mgr_locs.
    Gaps = missing data; overlaps = wrong data."""
    managers_content = (INTERNALS / "managers.py").read_text()

    # Structural (3): type system prevents gaps/overlaps (e.g. BlockPlacement
    # as a partition type that validates at construction)
    if re.search(
        r'class\s+BlockPlacement.*partition|class\s+ColumnPartition',
        managers_content, re.DOTALL
    ):
        return (3, "BlockPlacement structurally enforces partition")

    # Validated (2): explicit check that all columns are covered with no overlaps
    verify_match = re.search(
        r'def\s+_verify_integrity\(self\).*?(?=\n    def\s|\nclass\s|\Z)',
        managers_content, re.DOTALL
    )
    if verify_match:
        body = verify_match.group(0)
        # Check if it validates the partition (not just item count)
        if re.search(r'overlap|duplicate.*mgr_locs|set\(.*mgr_locs', body):
            return (2, "_verify_integrity checks for overlapping/duplicate placements")
        # It only checks total count, not partition
        if re.search(r'tot_items|len.*items.*!=', body):
            return (1, "_verify_integrity checks total items count but not partition (no overlap check)")

    return (0, "No column partition validation")


def check_03_verify_integrity_after_mutation() -> tuple[int, str]:
    """_verify_integrity must be called after insert/setitem/delete, not just
    at construction. Post-mutation corruption produces wrong column lookups."""
    managers_content = (INTERNALS / "managers.py").read_text()

    # Structural (3): mutations go through a method that always revalidates
    # (e.g., every mutation returns a new BlockManager with verification)
    mutation_methods = re.findall(
        r'def\s+(insert|iset|idelete|setitem)\(self.*?\).*?(?=\n    def\s|\nclass\s|\Z)',
        managers_content, re.DOTALL
    )
    if mutation_methods:
        all_verify = all(
            re.search(r'_verify_integrity\(\)|_rebuild_blknos_and_blklocs\(\)', m)
            for m in mutation_methods
        )
        if all_verify:
            return (3, "All mutation methods call _verify_integrity or _rebuild_blknos")

    # Validated (2): at least some mutation methods call _rebuild_blknos_and_blklocs
    rebuild_calls = len(re.findall(r'_rebuild_blknos_and_blklocs\(\)', managers_content))
    verify_calls = len(re.findall(r'_verify_integrity\(\)', managers_content))
    if rebuild_calls >= 3:
        return (2, f"_rebuild_blknos called {rebuild_calls} times (partial mutation coverage)")
    if verify_calls >= 2:
        return (2, f"_verify_integrity called {verify_calls} times")

    # Convention (1): from_blocks bypasses verification
    if re.search(r'verify_integrity\s*=\s*False', managers_content):
        return (1, "from_blocks bypasses verify_integrity (verify_integrity=False)")

    return (0, "No post-mutation integrity checks found")


def check_04_na_dtype_compatibility() -> tuple[int, str]:
    """na_value_for_dtype must return a value storable in that dtype.
    For numpy int64, NaN forces float coercion. Silent data loss if skipped."""
    cast_content = (DTYPES / "cast.py").read_text()
    missing_content = (DTYPES / "missing.py").read_text()

    # Structural (3): ALL dtype classes define na_value as a property/attribute
    # that is structurally compatible with their storage
    dtypes_content = (DTYPES / "dtypes.py").read_text()
    na_value_props = len(re.findall(r'na_value\s*[=:]\s*(?:NA|lib\.no_default|NaT|np\.nan)', dtypes_content))
    dtype_classes = len(re.findall(r'class\s+\w+Dtype\(', dtypes_content))
    if dtype_classes > 0 and na_value_props >= dtype_classes:
        return (3, f"All {dtype_classes} dtype classes define structural na_value")

    # Check if na_value_for_dtype exists and handles the int→float case
    na_func = re.search(
        r'def\s+na_value_for_dtype\(.*?\).*?(?=\ndef\s|\Z)',
        missing_content, re.DOTALL
    )
    if na_func:
        body = na_func.group(0)
        # Validated (2): function dispatches correctly with explicit type checks
        if re.search(r'is_integer_dtype|is_bool_dtype|is_float_dtype', body):
            return (2, "na_value_for_dtype dispatches by dtype family with type checks")

    # Convention (1): maybe_upcast exists but caller must remember to use it
    if re.search(r'def\s+maybe_upcast', cast_content):
        return (1, "maybe_upcast exists but callers must remember to invoke it")

    return (0, "No NA/dtype compatibility handling found")


def check_05_find_common_type_correctness() -> tuple[int, str]:
    """find_common_type result must hold all values from both inputs.
    Object fallback is the dangerous case."""
    cast_content = (DTYPES / "cast.py").read_text()
    dtypes_content = (DTYPES / "dtypes.py").read_text()

    # Structural (3): find_common_type returns a NewType that carries proof of compatibility
    if re.search(r'class\s+CommonDtype|NewType.*CommonDtype', cast_content):
        return (3, "find_common_type returns a proven-compatible type wrapper")

    # find_common_type uses overloads; find the implementation body by
    # extracting text between the last 'def find_common_type' and the next
    # top-level 'def' (not indented)
    all_fct = list(re.finditer(r'^def\s+find_common_type\b', cast_content, re.MULTILINE))
    if all_fct:
        start = all_fct[-1].start()  # last overload = real impl
        rest = cast_content[start:]
        # Find end: next top-level def
        end_match = re.search(r'\ndef\s+\w+\(', rest[1:])
        body = rest[:end_match.start() + 1] if end_match else rest
        # Validated (2): delegates to ExtensionDtype._get_common_dtype for EA types
        has_ea_dispatch = '_get_common_dtype' in body
        has_np_handling = 'np_find_common_type' in body or 'np.result_type' in body
        get_common_impls = len(re.findall(r'def\s+_get_common_dtype', dtypes_content))
        if has_ea_dispatch and get_common_impls >= 3:
            return (2, f"find_common_type delegates to _get_common_dtype ({get_common_impls} impls across dtype classes)")
        if has_ea_dispatch:
            return (2, "find_common_type delegates to _get_common_dtype for ExtensionDtype")

    # Convention (1): function exists
    if re.search(r'def\s+find_common_type', cast_content):
        return (1, "find_common_type exists but limited dtype family coverage")

    return (0, "No find_common_type function found")


def check_06_categorical_codes_in_range() -> tuple[int, str]:
    """Categorical codes must be in [-1, len(categories)).
    _simple_new bypasses validation."""
    cat_content = (ARRAYS / "categorical.py").read_text()

    # Structural (3): codes stored as a bounded integer type that prevents out-of-range
    if re.search(r'class\s+BoundedCodes|codes:\s*BoundedArray', cat_content):
        return (3, "Codes use a bounded integer type preventing out-of-range")

    # Validated (2): __init__ or _validate_codes checks bounds
    init_match = re.search(
        r'def\s+__init__\(self.*?\).*?(?=\n    def\s)',
        cat_content, re.DOTALL
    )
    validate_match = re.search(
        r'def\s+_validate.*codes.*?(?=\n    def\s|\nclass\s|\Z)',
        cat_content, re.DOTALL
    )
    # Match _simple_new flexibly (may have type: ignore comment, multiline args)
    simple_new = re.search(
        r'def\s+_simple_new\(.*?(?=\n    def\s|\nclass\s|\Z)',
        cat_content, re.DOTALL
    )

    has_validation = False
    if validate_match:
        body = validate_match.group(0)
        if re.search(r'codes.*(?:>=|>|<|<=).*len.*categories|out.*of.*bound|range.*check', body, re.IGNORECASE):
            has_validation = True
    if init_match:
        body = init_match.group(0)
        if re.search(r'_validate.*codes|codes.*(?:>=|>|<|<=)', body):
            has_validation = True

    bypasses_in_simple_new = False
    if simple_new:
        body = simple_new.group(0)
        if not re.search(r'_validate_codes|range.*check|bounds.*check|codes\.max|codes\.min', body, re.IGNORECASE):
            bypasses_in_simple_new = True

    if has_validation and not bypasses_in_simple_new:
        return (2, "Codes validated in constructor and _simple_new")
    if has_validation and bypasses_in_simple_new:
        return (1, "Codes validated in from_codes but _simple_new bypasses bounds check")

    return (0, "No codes range validation found")


def check_07_masked_array_length_consistency() -> tuple[int, str]:
    """BaseMaskedArray: data.length must equal mask.length.
    _simple_new bypasses validation."""
    masked_content = (ARRAYS / "masked.py").read_text()

    # Structural (3): data and mask stored together in a single validated structure
    if re.search(r'class\s+MaskedPair|@validator.*length', masked_content):
        return (3, "Data/mask stored in a validated structure ensuring length match")

    # Check __init__ for length validation
    init_match = re.search(
        r'def\s+__init__\(self.*?(?=\n    def\s)',
        masked_content, re.DOTALL
    )
    simple_new = re.search(
        r'def\s+_simple_new\(.*?(?=\n    def\s|\nclass\s|\Z)',
        masked_content, re.DOTALL
    )

    has_length_check = False
    if init_match:
        body = init_match.group(0)
        if re.search(r'len\(.*values.*\).*!=.*len\(.*mask.*\)|values\.shape.*!=.*mask\.shape|len\(.*data.*\).*!=.*len\(.*mask', body):
            has_length_check = True
        # Also check for the assertion pattern
        if re.search(r'assert.*len.*==|raise.*ValueError.*length|raise.*TypeError.*length', body):
            has_length_check = True

    bypasses = False
    if simple_new:
        body = simple_new.group(0)
        if not re.search(r'len\(|\.shape|assert', body):
            bypasses = True

    if has_length_check and not bypasses:
        return (2, "Length consistency checked in __init__ and _simple_new")
    if has_length_check and bypasses:
        return (1, "Length checked in __init__ but _simple_new bypasses check")

    # Convention: documented but not checked
    if re.search(r'same\s+length|must.*match.*length', masked_content, re.IGNORECASE):
        return (1, "Length consistency documented but not enforced everywhere")

    return (0, "No data/mask length validation found")


def check_08_timezone_consistency_concat() -> tuple[int, str]:
    """Mixing tz-aware and tz-naive datetimes in concat should raise,
    not silently coerce to object."""
    dtypes_content = (DTYPES / "dtypes.py").read_text()
    datetimelike_path = ARRAYS / "datetimelike.py"
    datetimelike_content = datetimelike_path.read_text() if datetimelike_path.exists() else ""

    # Structural (3): separate types for tz-aware and tz-naive
    if re.search(r'class\s+TzAwareDatetime.*class\s+TzNaiveDatetime', dtypes_content, re.DOTALL):
        return (3, "Separate types for tz-aware and tz-naive prevent mixing")

    # Validated (2): _get_common_dtype or _concat_same_type raises on tz mismatch
    # DatetimeTZDtype._get_common_dtype checks tz equality and returns None on mismatch
    # which causes find_common_type to fall to object — this is NOT a raise
    # Find just the _get_common_dtype body near DatetimeTZDtype (line-based search)
    lines = dtypes_content.split('\n')
    in_datetimetz = False
    get_common_body = ""
    for i, line in enumerate(lines):
        if 'class DatetimeTZDtype' in line:
            in_datetimetz = True
        elif in_datetimetz and re.match(r'^class\s', line):
            in_datetimetz = False
        if in_datetimetz and '_get_common_dtype' in line and 'def ' in line:
            # Capture until next def at same or lower indentation
            indent = len(line) - len(line.lstrip())
            body_lines = [line]
            for j in range(i + 1, min(i + 30, len(lines))):
                if lines[j].strip() and not lines[j].startswith(' ' * (indent + 1)):
                    break
                body_lines.append(lines[j])
            get_common_body = '\n'.join(body_lines)
            break

    if get_common_body:
        # Does it raise on tz mismatch?
        if re.search(r'raise\s+(?:Type|Value)Error.*tz', get_common_body, re.IGNORECASE):
            return (2, "DatetimeTZDtype._get_common_dtype raises on tz mismatch")
        # Does it check tz and silently return None (→ object)?
        if re.search(r't\.tz\s*==\s*self\.tz|\.tz\s*==', get_common_body):
            return (1, "_get_common_dtype checks tz equality but silently falls to object on mismatch")

    # Convention (1): tz mismatch mentioned in comments/error messages
    if re.search(r'tzawareness.*mismatch|tz.*mismatch', datetimelike_content, re.IGNORECASE):
        return (1, "Timezone mismatch mentioned but not enforced in concat path")

    return (0, "No timezone consistency check in concat path")


def check_09_duplicate_index_merge_warning() -> tuple[int, str]:
    """Merge on duplicate keys produces m*n rows. No warning by default.
    validate='one_to_one' exists but isn't the default."""
    merge_content = (CORE / "reshape" / "merge.py").read_text()

    # Structural (3): merge requires unique keys by type (e.g., UniqueIndex type)
    if re.search(r'UniqueIndex|class\s+ValidatedMergeKey', merge_content):
        return (3, "Merge uses a UniqueIndex type that prevents duplicate key issues")

    # Validated (2): validate parameter exists and checks for duplicates
    validate_match = re.search(
        r'def\s+_validate_validate_kwd\(.*?\).*?(?=\n    def\s|\nclass\s|\Z)',
        merge_content, re.DOTALL
    )
    if validate_match:
        body = validate_match.group(0)
        if re.search(r'one_to_one|one_to_many|many_to_one|is_unique', body):
            # But is it the default?
            default_match = re.search(r'validate\s*[:=]\s*(?:str\s*\|\s*)?None', merge_content)
            if default_match:
                return (1, "validate parameter exists but defaults to None (no duplicate check)")

    # Convention (1): validate parameter exists
    if re.search(r'validate\s*[:=]', merge_content):
        return (1, "validate parameter exists but defaults to None — duplicates unchecked")

    return (0, "No duplicate key validation in merge")


def check_10_multiindex_codes_in_range() -> tuple[int, str]:
    """MultiIndex codes[i][j] must be -1 or valid index into levels[i].
    _verify_integrity checks this on construction."""
    # MultiIndex is in indexes/multi.py
    multi_path = CORE / "indexes" / "multi.py"
    if not multi_path.exists():
        return (0, "multi.py not found")
    multi_content = multi_path.read_text()

    # Structural (3): codes stored as bounded integer arrays
    if re.search(r'BoundedCodes|class\s+ValidatedCodes', multi_content):
        return (3, "MultiIndex codes use bounded integer type")

    # Validated (2): _verify_integrity checks codes range
    verify_match = re.search(
        r'def\s+_verify_integrity\(.*?\).*?(?=\n    def\s|\nclass\s|\Z)',
        multi_content, re.DOTALL
    )
    if verify_match:
        body = verify_match.group(0)
        if re.search(r'codes.*(?:>=|>|<|<=).*len.*level|level.*length|out.*of.*bound', body, re.IGNORECASE):
            return (2, "_verify_integrity checks codes are in range for each level")
        if re.search(r'_verify_integrity|verify', body):
            return (2, "_verify_integrity exists for MultiIndex")

    # Convention (1): documented but not enforced everywhere
    if re.search(r'codes.*must.*valid|codes.*range|codes.*-1', multi_content, re.IGNORECASE):
        return (1, "Codes range documented but not enforced in all code paths")

    return (0, "No MultiIndex codes range validation found")


def check_11_cow_ref_tracking() -> tuple[int, str]:
    """Copy-on-Write depends on BlockValuesRefs tracking all references.
    Bypassing ref tracking causes silent mutation propagation."""
    blocks_content = (INTERNALS / "blocks.py").read_text()
    managers_content = (INTERNALS / "managers.py").read_text()

    # Structural (3): all block access goes through a ref-counted wrapper
    if re.search(r'class\s+RefCountedBlock|@property.*def\s+values.*ref', blocks_content, re.DOTALL):
        return (3, "Block values accessed only through ref-counted wrapper")

    # Check for BlockValuesRefs usage
    refs_in_blocks = len(re.findall(r'BlockValuesRefs|\.refs', blocks_content))
    refs_in_managers = len(re.findall(r'BlockValuesRefs|\.refs', managers_content))

    # Validated (2): refs consistently used in block creation and manager operations
    new_block_match = re.search(
        r'def\s+new_block\(.*?\).*?(?=\ndef\s|\Z)',
        blocks_content, re.DOTALL
    )
    if new_block_match:
        body = new_block_match.group(0)
        if re.search(r'refs', body):
            if refs_in_blocks >= 20 and refs_in_managers >= 10:
                return (2, f"BlockValuesRefs used extensively (blocks:{refs_in_blocks}, managers:{refs_in_managers})")

    # Convention (1): refs exist but not consistently used
    if refs_in_blocks >= 5:
        return (1, f"BlockValuesRefs present ({refs_in_blocks} refs in blocks) but coverage unclear")

    return (0, "No CoW reference tracking found")


def check_12_merge_key_dtype_compatibility() -> tuple[int, str]:
    """Merge key dtypes must be compatible. int64 vs float64 coercion
    can lose precision for large integers (>2^53)."""
    merge_content = (CORE / "reshape" / "merge.py").read_text()

    # Structural (3): merge keys wrapped in a type that validates compatibility
    if re.search(r'class\s+MergeKey.*validate|class\s+CompatibleKey', merge_content):
        return (3, "Merge keys use a typed wrapper that validates compatibility")

    # Validated (2): _get_merge_keys or similar does explicit dtype checking
    get_keys_match = re.search(
        r'def\s+_get_merge_keys\(.*?\).*?(?=\n    def\s|\nclass\s|\Z)',
        merge_content, re.DOTALL
    )
    if get_keys_match:
        body = get_keys_match.group(0)
        if re.search(r'dtype|astype|find_common_type|ensure_', body):
            return (2, "_get_merge_keys handles key dtype coercion")

    # Also check _get_join_indexers_and_make_result or _validate_operand
    if re.search(r'find_common_type|ensure_dtype|_get_merge_keys', merge_content):
        return (2, "Merge path includes dtype coercion via find_common_type")

    return (0, "No merge key dtype validation found")


def check_13_concat_compat_dtype_resolution() -> tuple[int, str]:
    """concat_compat must resolve heterogeneous dtypes correctly.
    Mixed numpy/ExtensionArray is the dangerous case."""
    concat_content = (DTYPES / "concat.py").read_text()

    # Structural (3): concat uses a type-safe dispatch that prevents wrong combinations
    if re.search(r'@overload.*concat_compat|class\s+TypedConcat', concat_content):
        return (3, "concat_compat uses type-safe dispatch")

    # Find the function
    func_match = re.search(
        r'def\s+concat_compat\(.*?\).*?(?=\ndef\s|\Z)',
        concat_content, re.DOTALL
    )
    if func_match:
        body = func_match.group(0)
        # Validated (2): handles EA/numpy mixing with explicit checks
        ea_handling = re.search(r'ExtensionArray|_concat_same_type', body)
        numpy_handling = re.search(r'np\.concatenate|numpy', body)
        common_type = re.search(r'find_common_type|common_dtype', body)
        if ea_handling and numpy_handling and common_type:
            return (2, "concat_compat handles EA/numpy mixing with find_common_type")
        if ea_handling and numpy_handling:
            return (2, "concat_compat handles both EA and numpy paths")

    # Convention (1): function exists
    if re.search(r'def\s+concat_compat', concat_content):
        return (1, "concat_compat exists but limited dtype dispatch")

    return (0, "No concat dtype resolution found")


# ── Harness ──────────────────────────────────────────────────────────────

INVARIANTS = [
    ("block_shape_placement", check_01_block_shape_placement_consistency),
    ("column_coverage_partition", check_02_column_coverage_partition),
    ("verify_integrity_mutations", check_03_verify_integrity_after_mutation),
    ("na_dtype_compatibility", check_04_na_dtype_compatibility),
    ("find_common_type", check_05_find_common_type_correctness),
    ("categorical_codes_range", check_06_categorical_codes_in_range),
    ("masked_array_length", check_07_masked_array_length_consistency),
    ("tz_consistency_concat", check_08_timezone_consistency_concat),
    ("duplicate_merge_warning", check_09_duplicate_index_merge_warning),
    ("multiindex_codes_range", check_10_multiindex_codes_in_range),
    ("cow_ref_tracking", check_11_cow_ref_tracking),
    ("merge_key_dtype", check_12_merge_key_dtype_compatibility),
    ("concat_dtype_resolution", check_13_concat_compat_dtype_resolution),
]

LEVEL_NAMES = {3: "structural", 2: "validated", 1: "convention", 0: "unguarded"}


def main() -> None:
    results = []
    for name, check_fn in INVARIANTS:
        score, explanation = check_fn()
        results.append((name, score, explanation))

    print("=" * 78)
    print(f"{'Invariant':<28} {'Score':<6} {'Level':<12} Explanation")
    print("-" * 78)
    for name, score, explanation in results:
        level = LEVEL_NAMES[score]
        print(f"{name:<28} {score:<6} {level:<12} {explanation}")
    print("=" * 78)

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
