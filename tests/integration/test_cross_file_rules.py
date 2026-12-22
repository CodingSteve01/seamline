"""The cross-file rules through the command line: configuration, gate with baseline, hook."""

from __future__ import annotations

import io
import json

import pytest

from seamline.adapters import config_file
from seamline.cli import main
from tests.conftest import Repo
from tests.shop_cs import BASE, PRICING, PRICING_COPY, STATIC_HELPERS, generator

RULES = "duplicate,sibling-override,sibling-classes,static-collaborator"


@pytest.fixture
def shop(repo: Repo) -> Repo:
    repo.write("Shop.Invoices/InvoiceGenerator.cs", BASE)
    repo.write("Shop.Invoices/RetailInvoiceGenerator.cs", generator("Retail"))
    repo.write("Shop.Pricing/DiscountRule.cs", PRICING)
    repo.write("seamline.toml", 'modules = ["Shop.*"]\n')
    repo.commit("feat: shop")
    return repo


def scan(repo: Repo, capsys: pytest.CaptureFixture[str], *flags: str) -> tuple[int, dict[str, int]]:
    code = main(["--repo", repo.path, "--detectors", RULES, "--json", *flags])
    findings = json.loads(capsys.readouterr().out)["findings"]
    counted: dict[str, int] = {}
    for f in findings:
        counted[f["detector"]] = counted.get(f["detector"], 0) + 1
    return code, counted


def test_every_rule_reports_on_a_fresh_repository(shop: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    shop.write("Shop.Invoices/WholesaleInvoiceGenerator.cs", generator("Wholesale"))
    shop.write("Shop.Pricing/Checkout/CheckoutDiscounts.cs", PRICING_COPY)
    shop.write("Shop.Pricing/PriceHelper.cs", STATIC_HELPERS)
    assert scan(shop, capsys) == (
        0, {"duplicate": 2, "sibling-override": 2, "sibling-classes": 1, "static-collaborator": 2},
    )  # fmt: skip


def test_the_gate_reports_what_a_change_adds_and_blocks_only_facts(
    shop: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = f"{shop.path}/.seamline/baseline.json"
    assert main(["--repo", shop.path, "--detectors", RULES, "--baseline", baseline, "--update-baseline"]) == 0
    capsys.readouterr()  # the baseline run prints its report
    shop.write("Shop.Pricing/Checkout/CheckoutDiscounts.cs", PRICING_COPY)
    shop.git("add", "-A")
    flags = ("--baseline", baseline, "--changed-since", "HEAD")
    assert scan(shop, capsys, *flags) == (0, {"duplicate": 1})
    shop.write("seamline.toml", 'modules = ["Shop.*"]\n[duplicate]\nseverity = "fact"\n')
    assert scan(shop, capsys, *flags) == (1, {"duplicate": 1})


def test_a_rule_can_be_switched_off_and_tuned(shop: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    shop.write("Shop.Pricing/PriceHelper.cs", STATIC_HELPERS)
    shop.write("seamline.toml", '[static-collaborator]\ntypes = ["I*Provider"]\nexclude = []\n')
    assert scan(shop, capsys)[1] == {"static-collaborator": 1}
    shop.write("seamline.toml", "[static-collaborator]\nenabled = false\n")
    assert scan(shop, capsys)[1] == {}


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("[duplicate]\nscope = 'galaxy'\n", "scope"),
        ("[duplicate]\nsize = 3\n", "unknown keys"),
        ("[static-collaborator]\nseverity = 'loud'\n", "severity"),
    ],
)
def test_wrong_rule_settings_are_refused(shop: Repo, toml: str, message: str) -> None:
    shop.write("seamline.toml", toml)
    with pytest.raises(config_file.ConfigError, match=message):
        config_file.load(shop.path, None, {})


def test_the_hook_tells_the_agent_about_a_copy_without_blocking(
    shop: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    shop.write("Shop.Pricing/Checkout/CheckoutDiscounts.cs", PRICING_COPY)
    edited = {"tool_input": {"file_path": f"{shop.path}/Shop.Pricing/Checkout/CheckoutDiscounts.cs"}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(edited)))
    assert main(["--claude-hook"]) == 0
    context = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "Copied code" in context
    assert "DiscountRule.cs" in context
