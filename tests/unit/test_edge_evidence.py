"""Where an edge comes from decides what a finding built on it may claim: facts need verified edges."""

from seamline.domain.detectors import cycles, forbidden
from seamline.domain.detectors.forbidden import Forbid
from seamline.domain.model import Kind
from seamline.domain.structure import Graph, ProjectMaps, build
from seamline.domain.symbols import extract

ORDER = extract("o.cs", "namespace Orders;\npublic class Order {}")
STATUS = extract("s.cs", "namespace Orders;\npublic enum Status { Open }")


def test_a_csharp_name_in_a_type_position_is_verified() -> None:
    uses = {
        "declaration": "Order order = null;",
        "new": "var o = new Order();",
        "generic": "List<Order> all;",
        "typeof": "var t = typeof(Order);",
        "cast": "var o = (Order)x;",
        "is": "if (x is Order o) {}",
        "base list": "} class Special : Order {",
        "parameter": "void Place(Order order) {}",
    }
    for case, code in uses.items():
        files = {
            "Api/A.cs": extract("a.cs", f"using Orders;\nnamespace Api;\nclass A {{ {code} }}"),
            "O/Order.cs": ORDER,
        }
        g = build(files, ProjectMaps())
        assert g.edges["Api/A.cs"] == {"O/Order.cs"}, case
        assert not g.inferred, case


def test_a_csharp_name_seen_only_as_a_member_access_is_inferred() -> None:
    """`Status.Open` may be the enum, or a property named Status: the compiler knows, a regular expression does not."""
    files = {
        "Api/A.cs": extract("a.cs", "using Orders;\nnamespace Api;\nclass A { bool Done() => Status.Open == 1; }"),
        "O/Status.cs": STATUS,
    }
    g = build(files, ProjectMaps())
    assert g.edges["Api/A.cs"] == {"O/Status.cs"}
    assert g.inferred == {("Api/A.cs", "O/Status.cs")}


def test_kotlin_names_count_as_verified() -> None:
    """Kotlin properties are camelCase by convention: a PascalCase name is a type, an object or a composable."""
    files = {
        "ui/Screen.kt": extract("a.kt", "package app.ui\nimport app.db.Dao\nclass Screen { val d: Dao? = null }"),
        "db/Dao.kt": extract("c.kt", "package app.db\nclass Dao"),
        "ui/Helper.kt": extract("d.kt", "package app.ui\nobject Helper"),
        "ui/Other.kt": extract("e.kt", "package app.ui\nclass Other { fun f() = Helper.x }"),
    }
    g = build(files, ProjectMaps())
    assert g.edges["ui/Screen.kt"] == {"db/Dao.kt"}
    assert g.edges["ui/Other.kt"] == {"ui/Helper.kt"}
    assert not g.inferred


def chain(pairs: list[tuple[str, str, bool]]) -> Graph:
    g = Graph()
    for a, b, verified in pairs:
        g.add(a, b, verified=verified)
    return g


MODULE = {f: f.split("/")[0] for f in ("orders/a.cs", "billing/b.cs", "billing/c.cs")}


def test_a_cycle_on_verified_edges_is_a_fact() -> None:
    g = chain([("orders/a.cs", "billing/b.cs", True), ("billing/b.cs", "orders/a.cs", True)])
    [finding] = cycles.detect(g, MODULE)
    assert finding.kind is Kind.RULE


def test_a_cycle_that_needs_an_inferred_edge_is_a_signal_naming_it() -> None:
    g = chain([("orders/a.cs", "billing/b.cs", True), ("billing/b.cs", "orders/a.cs", False)])
    [finding] = cycles.detect(g, MODULE)
    assert finding.kind is Kind.SMELL
    assert finding.evidence["unverified"] == "billing -> orders (billing/b.cs -> orders/a.cs)"


def test_a_verified_edge_wins_over_an_inferred_one() -> None:
    g = chain([("billing/b.cs", "orders/a.cs", False), ("billing/b.cs", "orders/a.cs", True)])
    assert not g.inferred
    g.add("billing/b.cs", "orders/a.cs", verified=False)
    assert not g.inferred


def test_a_forbidden_dependency_on_an_inferred_edge_is_a_signal() -> None:
    g = chain([("ui/A.kt", "db/D.kt", True), ("ui/A.kt", "db/E.kt", False)])
    found = forbidden.detect(g, (Forbid("ui/*", "db/*", "UI must not touch the database"),))
    assert [f.kind for f in found] == [Kind.RULE, Kind.SMELL]


def test_a_csharp_name_declared_in_two_visible_namespaces_is_inferred() -> None:
    """Without semantic resolution seamline cannot tell which `Order` the file means: both edges are guesses."""
    files = {
        "Api/A.cs": extract("a.cs", "using Orders;\nusing Legacy;\nnamespace Api;\nclass A { Order o; }"),
        "O/Order.cs": ORDER,
        "L/Order.cs": extract("l.cs", "namespace Legacy;\npublic class Order {}"),
    }
    g = build(files, ProjectMaps())
    assert g.edges["Api/A.cs"] == {"O/Order.cs", "L/Order.cs"}
    assert g.inferred == {("Api/A.cs", "O/Order.cs"), ("Api/A.cs", "L/Order.cs")}


def test_a_partial_type_in_one_namespace_stays_verified() -> None:
    """Several files, one namespace: one partial type, so the name is not ambiguous."""
    files = {
        "Api/A.cs": extract("a.cs", "using Orders;\nnamespace Api;\nclass A { Order o; }"),
        "O/Order.cs": extract("o.cs", "namespace Orders;\npublic partial class Order {}"),
        "O/Order.Lines.cs": extract("p.cs", "namespace Orders;\npublic partial class Order {}"),
    }
    g = build(files, ProjectMaps())
    assert g.edges["Api/A.cs"] == {"O/Order.cs", "O/Order.Lines.cs"}
    assert g.verified("Api/A.cs", "O/Order.cs")
    assert g.verified("Api/A.cs", "O/Order.Lines.cs")


def test_a_qualified_name_stays_verified_where_the_short_name_is_ambiguous() -> None:
    files = {
        "Api/A.cs": extract("a.cs", "using Orders;\nusing Legacy;\nnamespace Api;\nclass A { Orders.Order o; }"),
        "O/Order.cs": ORDER,
        "L/Order.cs": extract("l.cs", "namespace Legacy;\npublic class Order {}"),
    }
    g = build(files, ProjectMaps())
    assert g.verified("Api/A.cs", "O/Order.cs")
