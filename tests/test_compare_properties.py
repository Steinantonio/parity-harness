"""Property-based tests for the comparators (T-051).

Settings are derandomized so the suite is reproducible and never flaky.
"""

from __future__ import annotations

import copy
import json
import re
import unicodedata
from typing import Any

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from parity_harness.cases import Case
from parity_harness.compare import Difference, compare

PROFILE = settings(
    derandomize=True,
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)

KEYS = st.text(alphabet="abcdefg", min_size=1, max_size=3)
LEAVES = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**6), max_value=10**6),
    st.floats(
        min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False
    ),
    st.text(max_size=8),
)
JSON_VALUES = st.recursive(
    LEAVES,
    lambda children: st.one_of(
        st.lists(children, max_size=4),
        st.dictionaries(KEYS, children, max_size=4),
    ),
    max_leaves=12,
)

# Strings that exercise composed/decomposed forms.
UNICODE_PIECES = st.sampled_from(
    ["e", "́", "é", "a", "̊", "å", "A", " ", "ẛ̣", "가"]
)
UNICODE_TEXT = st.lists(UNICODE_PIECES, max_size=8).map("".join)


def make_case(compare_name: str, expected: Any, **extra: Any) -> Case:
    return Case(
        id="p", op="op", input=None, expected=expected, compare=compare_name, **extra
    )


def canon(value: Any) -> Any:
    """Independent oracle for strict equality (NFC strings, numbers by value)."""
    if isinstance(value, bool):
        return ("b", value)
    if isinstance(value, (int, float)):
        return ("n", float(value))
    if isinstance(value, str):
        return ("s", unicodedata.normalize("NFC", value))
    if value is None:
        return ("z",)
    if isinstance(value, list):
        return ("l", tuple(canon(item) for item in value))
    return ("d", frozenset((key, canon(item)) for key, item in value.items()))


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def scalar_paths(value: Any, prefix: tuple = ()) -> list[tuple]:
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in scalar_paths(v, prefix + (k,))]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in scalar_paths(v, prefix + (i,))]
    return [prefix]


def get_at(value: Any, path: tuple) -> Any:
    for step in path:
        value = value[step]
    return value


def replace_at(value: Any, path: tuple, new: Any) -> Any:
    if not path:
        return copy.deepcopy(new)
    result = copy.deepcopy(value)
    parent = get_at(result, path[:-1])
    parent[path[-1]] = copy.deepcopy(new)
    return result


def assert_difference_ok(diff: Difference, expected: Any) -> None:
    """`field` names a path present in `expected` (or `value`); values serialize."""
    if diff.field != "value":
        node = expected
        for token in re.findall(r"[^.\[\]]+|\[\d+\]", diff.field):
            if token.startswith("["):
                assert isinstance(node, list), diff
                node = node[int(token[1:-1])]
            else:
                assert isinstance(node, dict) and token in node, diff
                node = node[token]
    json.dumps([diff.expected, diff.actual], allow_nan=False)


# ---------------------------------------------------------------- reflexivity


@PROFILE
@given(JSON_VALUES, st.floats(min_value=0, max_value=100, allow_nan=False))
def test_reflexivity(value: Any, tolerance: float) -> None:
    assert compare(make_case("exact", value), copy.deepcopy(value)) is None
    assert compare(make_case("json-subset", value), copy.deepcopy(value)) is None
    case = make_case("tolerance", value, tolerance=tolerance)
    assert compare(case, copy.deepcopy(value)) is None


# ------------------------------------------------------------ NFC / key order


@PROFILE
@given(UNICODE_TEXT, st.sampled_from(["NFC", "NFD"]), st.sampled_from(["NFC", "NFD"]))
def test_nfc_nfd_equivalence(text: str, form_a: str, form_b: str) -> None:
    left = unicodedata.normalize(form_a, text)
    right = unicodedata.normalize(form_b, text)
    for name in ("exact", "json-subset"):
        assert compare(make_case(name, [left, {"k": left}]), [right, {"k": right}]) is None
    case = make_case("tolerance", [left], tolerance=0.0)
    assert compare(case, [right]) is None


def shuffle_keys(value: Any, data: st.DataObject) -> Any:
    if isinstance(value, dict):
        items = data.draw(st.permutations(list(value.items())))
        return {k: shuffle_keys(v, data) for k, v in items}
    if isinstance(value, list):
        return [shuffle_keys(v, data) for v in value]
    return value


@PROFILE
@given(JSON_VALUES, st.data())
def test_key_order_invariance(value: Any, data: st.DataObject) -> None:
    shuffled = shuffle_keys(value, data)
    assert compare(make_case("exact", value), shuffled) is None
    assert compare(make_case("json-subset", value), shuffled) is None
    assert compare(make_case("tolerance", value, tolerance=0.0), shuffled) is None


# ------------------------------------------------------------------ exact


@PROFILE
@given(JSON_VALUES, JSON_VALUES, st.data())
def test_exact_detects_single_leaf_change(
    value: Any, new: Any, data: st.DataObject
) -> None:
    paths = scalar_paths(value)
    assume(paths)
    path = data.draw(st.sampled_from(paths))
    assume(canon(get_at(value, path)) != canon(new))
    mutated = replace_at(value, path, new)
    diff = compare(make_case("exact", value), mutated)
    assert diff is not None
    assert_difference_ok(diff, value)


@PROFILE
@given(st.integers(min_value=-5, max_value=5))
def test_exact_bool_int_swaps(number: int) -> None:
    for left, right in ((bool(number), number), (number, bool(number))):
        if isinstance(left, int) and not isinstance(left, bool) and left not in (0, 1):
            continue
        assert compare(make_case("exact", [left]), [right]) is not None
        assert compare(make_case("exact", {"k": left}), {"k": right}) is not None
        assert compare(make_case("tolerance", [left], tolerance=10.0), [right]) is not None
        assert compare(make_case("json-subset", [left]), [right]) is not None


# -------------------------------------------------------------- json-subset


def add_extras(value: Any, data: st.DataObject, added: list[int]) -> Any:
    if isinstance(value, dict):
        result = {k: add_extras(v, data, added) for k, v in value.items()}
        for index in range(data.draw(st.integers(0, 2))):
            result[f"X{index}"] = data.draw(JSON_VALUES)
            added.append(1)
        return result
    if isinstance(value, list):
        return [add_extras(v, data, added) for v in value]
    return value


@PROFILE
@given(JSON_VALUES, st.data())
def test_subset_extra_actual_keys_never_diverge(value: Any, data: st.DataObject) -> None:
    added: list[int] = []
    actual = add_extras(value, data, added)
    assert compare(make_case("json-subset", value), actual) is None
    if added:
        assert compare(make_case("exact", value), actual) is not None


@PROFILE
@given(JSON_VALUES, JSON_VALUES, st.data())
def test_subset_changed_leaf_diverges(value: Any, new: Any, data: st.DataObject) -> None:
    paths = scalar_paths(value)
    assume(paths)
    path = data.draw(st.sampled_from(paths))
    assume(canon(get_at(value, path)) != canon(new))
    diff = compare(make_case("json-subset", value), replace_at(value, path, new))
    assert diff is not None
    assert_difference_ok(diff, value)


def dict_paths(value: Any, prefix: tuple = ()) -> list[tuple]:
    found: list[tuple] = []
    if isinstance(value, dict):
        found.extend(prefix + (key,) for key in value)
        for key, item in value.items():
            found.extend(dict_paths(item, prefix + (key,)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(dict_paths(item, prefix + (index,)))
    return found


@PROFILE
@given(JSON_VALUES, st.data())
def test_subset_removed_expected_key_diverges(value: Any, data: st.DataObject) -> None:
    candidates = dict_paths(value)
    assume(candidates)
    path = data.draw(st.sampled_from(candidates))
    actual = copy.deepcopy(value)
    del get_at(actual, path[:-1])[path[-1]]
    diff = compare(make_case("json-subset", value), actual)
    assert diff is not None
    assert_difference_ok(diff, value)


# ---------------------------------------------------------------- tolerance


@PROFILE
@given(
    JSON_VALUES,
    st.floats(min_value=0.01, max_value=10, allow_nan=False),
    st.floats(min_value=-0.5, max_value=0.5, allow_nan=False),
)
def test_tolerance_small_shift_passes(value: Any, tolerance: float, fraction: float) -> None:
    expected = {"payload": value, "n": 1.0}
    actual = copy.deepcopy(expected)
    for path in scalar_paths(expected):
        leaf = get_at(expected, path)
        if is_number(leaf):
            actual = replace_at(actual, path, leaf + tolerance * fraction)
    case = make_case("tolerance", expected, tolerance=tolerance)
    assert compare(case, actual) is None


@PROFILE
@given(
    JSON_VALUES,
    st.floats(min_value=0.01, max_value=10, allow_nan=False),
    st.sampled_from([1, -1]),
    st.data(),
)
def test_tolerance_large_shift_fails(
    value: Any, tolerance: float, sign: int, data: st.DataObject
) -> None:
    expected = {"payload": value, "n": 1.0}
    numeric = [p for p in scalar_paths(expected) if is_number(get_at(expected, p))]
    path = data.draw(st.sampled_from(numeric))
    shifted = get_at(expected, path) + sign * (2 * tolerance + 1e-3)
    actual = replace_at(expected, path, shifted)
    case = make_case("tolerance", expected, tolerance=tolerance)
    diff = compare(case, actual)
    assert diff is not None
    assert_difference_ok(diff, expected)


@PROFILE
@given(JSON_VALUES, JSON_VALUES, st.data())
def test_tolerance_non_numeric_leaves_are_strict(
    value: Any, new: Any, data: st.DataObject
) -> None:
    paths = [p for p in scalar_paths(value) if not is_number(get_at(value, p))]
    assume(paths)
    path = data.draw(st.sampled_from(paths))
    assume(canon(get_at(value, path)) != canon(new))
    case = make_case("tolerance", value, tolerance=1000.0)
    assert compare(case, replace_at(value, path, new)) is not None


# --------------------------------------------------------------------- ids

IDS = st.lists(
    st.text(alphabet="abcdefghij0123456789", min_size=1, max_size=4),
    min_size=1,
    max_size=8,
    unique=True,
)


@PROFILE
@given(IDS, st.data())
def test_ids_permutation(ids: list[str], data: st.DataObject) -> None:
    permuted = data.draw(st.permutations(ids))
    case = make_case("ids", ids, path="ids")
    diff = compare(case, {"ids": permuted})
    if permuted == ids:
        assert diff is None
    else:
        assert diff is not None
        assert diff.field == "ids"
        json.dumps([diff.expected, diff.actual], allow_nan=False)
    projected = {"results": [{"id": item, "score": 1} for item in permuted]}
    case = make_case("ids", ids, path="results[].id")
    assert (compare(case, projected) is None) == (permuted == ids)


# ------------------------------------------------------------- path not found


@PROFILE
@given(JSON_VALUES, JSON_VALUES)
def test_missing_path_is_divergence(expected: Any, actual: Any) -> None:
    # Keys are drawn from a-g, so "zz" is never present in a generated dict.
    # A plain segment never projects over a list, empty or not: only an explicit
    # `name[]` segment does (docs/comparators.md rule 8).
    cases = [
        make_case("exact", expected, path="zz"),
        make_case("tolerance", expected, path="zz", tolerance=1.0),
        make_case("ids", expected, path="zz"),
    ]
    for case in cases:
        diff = compare(case, actual)
        assert diff is not None
        assert diff.field == "zz (path not found)"
        assert diff.actual is None
        json.dumps([diff.expected, diff.actual], allow_nan=False)
