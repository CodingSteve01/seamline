import pytest

from seamline.domain.graph import connected_groups
from seamline.domain.paths import PathPolicy, is_test
from seamline.domain.stats import geometric_mean, jaccard, percentile_ranks, perplexity, wilson_lower


def test_wilson_lower_bound_trusts_more_observations() -> None:
    assert wilson_lower(3, 3) < wilson_lower(30, 30) < 1.0
    assert wilson_lower(0, 0) == 0.0


def test_perplexity_counts_evenly_spread_categories() -> None:
    assert perplexity([1, 1, 1, 1]) == pytest.approx(4.0)
    assert perplexity([5]) == pytest.approx(1.0)
    assert perplexity([]) == 1.0


def test_percentile_ranks_share_ties_and_need_two_values() -> None:
    assert percentile_ranks({"a": 1, "b": 1, "c": 3}) == {"a": 0.25, "b": 0.25, "c": 1.0}
    assert percentile_ranks({"a": 7}) == {"a": 0.5}


def test_geometric_mean_is_low_when_one_dimension_is_low() -> None:
    assert geometric_mean([1.0, 1.0, 0.0]) < 0.25 < geometric_mean([0.9, 0.9, 0.9])


def test_jaccard() -> None:
    assert jaccard(5, 10, 10) == pytest.approx(5 / 15)
    assert jaccard(0, 0, 0) == 0.0


def test_pairs_sharing_a_file_form_one_group() -> None:
    assert connected_groups([("a", "b"), ("x", "y"), ("b", "c")]) == [["a", "b", "c"], ["x", "y"]]


@pytest.mark.parametrize(
    "path", ["Web/cypress/e2e/Orders.cy.js", "app/src/androidTest/X.kt", "Shop.Tests.Unit/A.cs", "x.spec.ts"]
)
def test_test_paths_are_recognised(path: str) -> None:
    assert is_test(path)


@pytest.mark.parametrize(
    "path",
    ["Data/Migrations/2024_Init.cs", "Data/CompiledModels/ShopContextModelBuilder.cs", "Data/ShopModelSnapshot.cs"],
)
def test_generated_entity_framework_code_is_not_judged(path: str) -> None:
    assert not PathPolicy().is_code(path)
