from seamline.domain.detectors import sibling_classes, sibling_overrides, static_collaborator
from seamline.domain.languages import outline_of
from seamline.domain.model import Kind
from seamline.domain.outline import Outline
from tests.shop_cs import (
    BASE,
    EXPORTER_BASE,
    OTHER_VALIDATE,
    STATIC_HELPERS,
    exporter,
    generator,
)


def outlines(files: dict[str, str]) -> dict[str, Outline]:
    return {path: outline_of(path, text) for path, text in files.items()}


GENERATORS = {
    "invoices/InvoiceGenerator.cs": BASE,
    "invoices/RetailInvoiceGenerator.cs": generator("Retail"),
    "invoices/WholesaleInvoiceGenerator.cs": generator("Wholesale"),
    "invoices/ExportInvoiceGenerator.cs": generator("Export", validate=OTHER_VALIDATE, address=""),
}


def test_identical_overrides_in_sibling_classes_are_one_finding_per_method() -> None:
    found = sibling_overrides.detect(outlines(GENERATORS), sibling_overrides.SiblingOverrideRule())
    assert [(f.identity.split("\0")[0], f.files) for f in found] == [
        ("InvoiceGenerator.ResolveAddress", ("invoices/RetailInvoiceGenerator.cs", "invoices/WholesaleInvoiceGenerator.cs")),
        ("InvoiceGenerator.Validate", ("invoices/RetailInvoiceGenerator.cs", "invoices/WholesaleInvoiceGenerator.cs")),
    ]  # fmt: skip
    assert found[0].kind is Kind.SMELL
    assert found[0].line > 0
    assert "base class" in found[0].principle


def test_short_overrides_and_bases_outside_the_repository_are_left_alone() -> None:
    assert sibling_overrides.detect(outlines(GENERATORS), sibling_overrides.SiblingOverrideRule(min_tokens=60)) == []
    without_base = {p: t for p, t in GENERATORS.items() if p != "invoices/InvoiceGenerator.cs"}
    assert sibling_overrides.detect(outlines(without_base), sibling_overrides.SiblingOverrideRule()) == []


def test_severity_fact_makes_a_rule_that_blocks() -> None:
    rule = sibling_overrides.SiblingOverrideRule(severity="fact")
    assert {f.kind for f in sibling_overrides.detect(outlines(GENERATORS), rule)} == {Kind.RULE}


EXPORTERS = {
    "export/OrderExporter.cs": EXPORTER_BASE,
    "export/BookOrderExporter.cs": exporter("Book"),
    "export/MusicOrderExporter.cs": exporter("Music"),
}


def test_sibling_classes_that_differ_in_names_only_are_near_identical() -> None:
    found = sibling_classes.detect(outlines(EXPORTERS), sibling_classes.SiblingClassesRule())
    assert [f.files for f in found] == [("export/BookOrderExporter.cs", "export/MusicOrderExporter.cs")]
    assert found[0].factor == 1.0
    assert found[0].evidence["equal_members"] == 4
    assert "intermediate base" in found[0].principle


def test_siblings_with_much_code_of_their_own_are_not_near_identical() -> None:
    own = "".join(
        f"    public int Own{i}(Order o) {{ var x = o.Lines.Count * {i}; return x + o.Id.Length - {i}; }}\n"
        for i in range(12)
    )
    files = {**EXPORTERS, "export/MusicOrderExporter.cs": exporter("Music", extra=own)}
    assert sibling_classes.detect(outlines(files), sibling_classes.SiblingClassesRule()) == []
    pairs = [f.files for f in sibling_classes.detect(outlines(GENERATORS), sibling_classes.SiblingClassesRule())]
    assert pairs == [("invoices/RetailInvoiceGenerator.cs", "invoices/WholesaleInvoiceGenerator.cs")]


def test_static_methods_that_take_a_collaborator_are_found() -> None:
    found = static_collaborator.detect(
        outlines({"pricing/PriceHelper.cs": STATIC_HELPERS}), static_collaborator.StaticCollaboratorRule()
    )
    assert [(f.identity, f.line, f.evidence["parameter"]) for f in found] == [
        ("PriceHelper.PriceLines(Order,ITaxCalculator,int)", 5, "ITaxCalculator taxes"),
        ("PriceHelper.Ship(Order,IShippingService?,IList<IOrderService>)", 17, "IShippingService? shipping"),
    ]
    assert found[0].files == ("pricing/PriceHelper.cs",)
    assert "inject" in found[0].principle


def test_collaborator_patterns_and_exclusions_are_configurable() -> None:
    rule = static_collaborator.StaticCollaboratorRule(types=("I*Provider",), exclude=())
    found = static_collaborator.detect(outlines({"p.cs": STATIC_HELPERS}), rule)
    assert [f.evidence["method"] for f in found] == ["PriceHelper.Format"]


def test_a_group_of_near_identical_siblings_is_one_finding() -> None:
    files = {**EXPORTERS, **{f"export/{k}OrderExporter.cs": exporter(k) for k in ("Film", "Game")}}
    [found] = sibling_classes.detect(outlines(files), sibling_classes.SiblingClassesRule())
    assert found.files == tuple(sorted(f for f in files if f != "export/OrderExporter.cs"))
    assert found.evidence["classes"] == "BookOrderExporter, FilmOrderExporter, GameOrderExporter, MusicOrderExporter"


def test_a_sibling_with_a_quarter_of_its_own_code_is_still_near_identical() -> None:
    own = "".join(
        f"    public int Own{i}(Order o) {{ var x = o.Lines.Count * 3; return x + o.Id.Length; }}\n" for i in (1, 2)
    )
    files = {**EXPORTERS, "export/MusicOrderExporter.cs": exporter("Music", extra=own)}
    [found] = sibling_classes.detect(outlines(files), sibling_classes.SiblingClassesRule())
    assert 0.7 <= found.factor < 0.8


def test_bases_of_the_same_name_in_different_namespaces_make_no_siblings() -> None:
    """Sales.Base and Billing.Base are two classes: their subclasses share no base to move an override into."""
    body = "{ public override void Handle(Order order) { " + "Log(order.Id); Audit(order.Total); " * 10 + "} }"
    files = {
        "sales/Base.cs": "namespace Sales; public abstract class Base { public abstract void Handle(Order order); }",
        "billing/Base.cs": "namespace Billing { public abstract class Base { public abstract void Handle(Order o); } }",
        "sales/SalesHandler.cs": "namespace Sales; public class SalesHandler : Base " + body,
        "billing/BillingHandler.cs": "namespace Billing; public class BillingHandler : Base " + body,
    }
    assert sibling_overrides.detect(outlines(files), sibling_overrides.SiblingOverrideRule()) == []
    assert sibling_classes.detect(outlines(files), sibling_classes.SiblingClassesRule()) == []
    same = {**files, "billing/Base.cs": files["billing/Base.cs"].replace("Billing", "Sales")}
    same["billing/BillingHandler.cs"] = same["billing/BillingHandler.cs"].replace("Billing;", "Sales;")
    assert sibling_overrides.detect(outlines(same), sibling_overrides.SiblingOverrideRule()) != []
