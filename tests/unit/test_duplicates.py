from dataclasses import replace

from seamline.domain.detectors import duplicates
from seamline.domain.detectors.duplicates import DuplicateRule
from seamline.domain.tokens import fingerprints
from tests.shop_cs import PRICING, PRICING_COPY, SHORT_COPY

FILES = {
    "Shop.Pricing/DiscountRule.cs": PRICING,
    "Shop.Pricing/Checkout/CheckoutDiscounts.cs": PRICING_COPY,
    "Shop.Pricing/Rounding.cs": SHORT_COPY,
}
MODULES = {path: path.split("/")[0] for path in FILES}
DEFAULT = DuplicateRule()


def detect(
    files: dict[str, str], rule: DuplicateRule = DEFAULT, focus: frozenset[str] = frozenset()
) -> list[tuple[str, ...]]:
    prints = {path: fingerprints(text) for path, text in files.items()}
    modules = {path: path.split("/")[0] for path in files}
    found = duplicates.detect(prints, files.__getitem__, modules, focus, rule)
    return [f.files for f in found]


def test_a_copy_with_a_renamed_type_and_an_extra_statement_is_found() -> None:
    prints = {path: fingerprints(text) for path, text in FILES.items()}
    [found] = duplicates.detect(prints, FILES.__getitem__, MODULES, frozenset(), DuplicateRule())
    assert found.files == ("Shop.Pricing/Checkout/CheckoutDiscounts.cs", "Shop.Pricing/DiscountRule.cs")
    assert found.line == 9  # the method signature: `public void` starts the block
    assert int(found.evidence["lines"]) >= 15
    assert found.evidence["other_line"] == 5
    assert 0.8 <= found.factor < 1.0


def test_a_short_copy_is_below_the_minimum() -> None:
    assert detect(FILES, replace(DuplicateRule(), min_lines=25)) == []
    assert ("Shop.Pricing/DiscountRule.cs", "Shop.Pricing/Rounding.cs") not in detect(FILES)


def test_scope_limits_whom_a_file_is_compared_with() -> None:
    moved = {"Shop.Pricing/DiscountRule.cs": PRICING, "Shop.Checkout/CheckoutDiscounts.cs": PRICING_COPY}
    assert detect(moved) == []
    assert len(detect(moved, replace(DuplicateRule(), scope="repo"))) == 1
    assert detect(FILES, replace(DuplicateRule(), scope="directory")) == []


def test_focus_finds_the_same_copies_as_the_whole_repository() -> None:
    whole = detect(FILES)
    assert detect(FILES, focus=frozenset({"Shop.Pricing/DiscountRule.cs"})) == whole
    assert detect(FILES, focus=frozenset({"Shop.Pricing/Rounding.cs"})) == []


def test_renamed_identifiers_count_as_equal_only_when_configured() -> None:
    renamed = PRICING_COPY.replace("coupon", "voucher").replace("discount", "reduction").replace("line", "row")
    files = {"Shop.Pricing/DiscountRule.cs": PRICING, "Shop.Pricing/Renamed.cs": renamed}
    assert detect(files) == []
    assert len(detect(files, replace(DuplicateRule(), identifiers="any"))) == 1


def test_identity_survives_moving_the_copy_and_the_kind_follows_the_severity() -> None:
    prints = {path: fingerprints(text) for path, text in FILES.items()}
    before = duplicates.detect(prints, FILES.__getitem__, MODULES, frozenset(), DuplicateRule(severity="fact"))
    shifted = {**FILES, "Shop.Pricing/DiscountRule.cs": "\n\n" + PRICING}
    prints = {path: fingerprints(text) for path, text in shifted.items()}
    after = duplicates.detect(prints, shifted.__getitem__, MODULES, frozenset(), DuplicateRule(severity="fact"))
    assert [f.fingerprint for f in before] == [f.fingerprint for f in after]
    assert before[0].kind.value == "rule"
    assert before[0].counted


GUARDED = """public sealed class InvoiceTotals
{
    public void Price(Invoice invoice, Side side)
    {
        foreach (var line in invoice.Lines)
        {
            var amounts = line.Items
                .Select(i =>
                    (
                        i.ItemId,
                        Amount: (side == Side.Buy ? i.BuyAmount : i.SellAmount) ?? 0m
                    )
                )
                .ToList();
{extra}
            ledger.Link(invoice, line.Id, amounts);
            line.Price =
                line.Quantity > 0m
                    ? Math.Round(
                        amounts.Sum(a => a.Amount) / line.Quantity,
                        PriceDecimals,
                        MidpointRounding.AwayFromZero
                    )
                    : 0m;
        }
    }
}
"""


def test_a_copy_with_a_guard_and_a_cleanup_call_inserted_is_one_block() -> None:
    guard = "            if (amounts.All(a => a.Amount == 0m))\n                continue;\n"
    cleanup = "            ledger.UnlinkAll(invoice, line.Id);"
    files = {
        "Shop.Billing/InvoiceTotals.cs": GUARDED.replace("{extra}", guard.rstrip("\n")),
        "Shop.Billing/Pricing/InvoicePricing.cs": GUARDED.replace("{extra}", cleanup),
    }
    assert len(detect(files)) == 1


def test_a_shared_list_of_imports_is_no_copy() -> None:
    header = "".join(f"using Shop.Module{n}.Contracts;\n" for n in range(20)) + "namespace Shop.Billing;\n\n"
    body = GUARDED.replace("{extra}", "")
    files = {"Shop.Billing/InvoiceTotals.cs": header + body, "Shop.Billing/Other/InvoicePricing.cs": header + body}
    prints = {path: fingerprints(text) for path, text in files.items()}
    found = duplicates.detect(prints, files.__getitem__, dict.fromkeys(files, "Shop.Billing"), frozenset(), DEFAULT)
    assert [f.line for f in found] == [23]  # the class, not the imports above it
