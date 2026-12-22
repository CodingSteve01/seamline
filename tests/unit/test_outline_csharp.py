from seamline.domain.languages import outline_of
from seamline.domain.outline import Member, Outline
from tests.shop_cs import BASE, STATIC_HELPERS, exporter, generator


def members(source: str, type_name: str) -> dict[str, Member]:
    found = outline_of("x.cs", source)
    return {m.name: m for t in found.types if t.name == type_name for m in t.members}


def test_types_bases_and_lines_are_read() -> None:
    found = outline_of("Retail.cs", generator("Retail"))
    [declared] = found.types
    assert (declared.name, declared.kind, declared.bases, declared.line) == (
        "RetailInvoiceGenerator", "class", ("InvoiceGenerator", "IDisposable"), 6,
    )  # fmt: skip
    assert "sealed" in declared.modifiers


def test_methods_expression_bodies_and_field_initialisers_are_members() -> None:
    found = members(generator("Retail"), "RetailInvoiceGenerator")
    assert sorted(found) == ["Dispose", "ResolveAddress", "Validate", "_taxes"]
    assert found["Validate"].kind == "method"
    assert "override" in found["Validate"].modifiers
    assert found["Validate"].tokens > 30
    assert found["ResolveAddress"].tokens > 15
    assert found["_taxes"].kind == "field"
    assert found["Dispose"].tokens == 0


def test_equal_bodies_have_equal_digests_and_renamed_ones_equal_shapes() -> None:
    retail = members(generator("Retail"), "RetailInvoiceGenerator")
    export = members(generator("Export", extra="    void Extra() { }\n"), "ExportInvoiceGenerator")
    assert retail["Validate"].digest == export["Validate"].digest
    book, music = members(exporter("Book"), "BookOrderExporter"), members(exporter("Music"), "MusicOrderExporter")
    assert book["Line"].digest != music["Line"].digest
    assert book["Line"].shape == music["Line"].shape


def test_parameters_keep_types_without_modifiers_attributes_and_defaults() -> None:
    found = members(STATIC_HELPERS, "PriceHelper")
    assert [(p.type, p.name) for p in found["PriceLines"].params] == [
        ("Order", "order"), ("ITaxCalculator", "taxes"), ("int", "digits"),
    ]  # fmt: skip
    assert [(p.type, p.receiver) for p in found["Reload"].params] == [("IOrderRepository", True), ("Order", False)]
    assert [p.type for p in found["Ship"].params] == ["Order", "IShippingService?", "IList<IOrderService>"]
    assert found["Ship"].line == 17
    assert "static" in found["Ship"].modifiers
    assert "static" not in found["Instance"].modifiers


def test_constructors_properties_and_abstract_members() -> None:
    found = members(exporter("Book"), "BookOrderExporter")
    assert found["BookOrderExporter"].kind == "ctor"
    assert found["Header"].kind == "property"
    assert found["Header"].tokens > 0
    base = members(BASE, "InvoiceGenerator")
    assert base["Validate"].tokens == 0
    assert "abstract" in base["Validate"].modifiers


def test_nested_types_strings_and_comments_do_not_confuse_the_walker() -> None:
    source = """namespace Shop {
    // class Fake : Base { }
    public class Outer : Base<Order>, IThing {
        private const string Brace = "}{";
        private string Path = @"C:\\temp\\";
        public class Inner : Outer { public override void Run() { var s = "{"; } }
        public (int, string) Pair(int a) => (a, "x");
        public int this[int i] { get { return i; } }
        public void Generic<T>() where T : class { }
    }
}
"""
    found = outline_of("x.cs", source)
    assert [(t.name, t.bases) for t in found.types] == [("Outer", ("Base", "IThing")), ("Inner", ("Outer",))]
    assert sorted(m.name for m in found.types[0].members) == ["Brace", "Generic", "Pair", "Path", "this"]


def test_other_languages_have_no_outline_yet() -> None:
    assert outline_of("a.ts", "export class A extends B { run() { } }") == Outline()
