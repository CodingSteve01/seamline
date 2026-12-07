from seamline.domain.detectors import cycles, forbidden, hubs, misplaced
from seamline.domain.detectors.forbidden import Forbid
from seamline.domain.model import Finding, HistorySummary, Kind, Report, StructureSummary
from seamline.domain.structure import CsProject, Graph, ProjectMaps, build, module_of, strongly_connected
from seamline.domain.symbols import extract, pascal
from seamline.render import text

VUE = """<template>
  <ActiveFilterCard :x="1" /><order-row v-for="o in orders" />
</template>
<script setup lang="ts">
import { formatDate } from '~/utils/dates'
import type { Order } from '#shared/order'
import Child from './Child.vue'
// import { gone } from './commented'
const orders = useOrders()
</script>"""


def test_vue_imports_tags_and_auto_imports() -> None:
    s = extract("app/pages/orders.vue", VUE)
    assert s.imports == ("~/utils/dates", "#shared/order", "./Child.vue")
    assert {"ActiveFilterCard", "OrderRow", "useOrders"} <= s.idents


def test_typescript_dynamic_imports_and_reexports() -> None:
    s = extract("a.ts", "export * from './b'\nconst c = await import('./c')\nconst d = require('./d')")
    assert s.imports == ("./b", "./c", "./d")


def test_kotlin_package_imports_and_top_level_declarations() -> None:
    text = "package de.app.ui\n\nimport de.app.db.DBHelper\nimport de.app.domain.*\n\nclass ToursFragment : Fragment()\nfun String.pretty() = this\n"
    s = extract("ToursFragment.kt", text)
    assert (s.namespace, s.imports, s.declares) == (
        "de.app.ui",
        ("de.app.db.DBHelper", "de.app.domain.*"),
        ("ToursFragment", "pretty"),
    )


def test_csharp_namespace_usings_and_types() -> None:
    text = "global using Shared.Kernel;\nusing Orders.Domain;\nusing X = Foo.Bar;\nnamespace Orders.Api;\npublic sealed record OrderDto(int Id);\npublic class OrdersController {}"
    s = extract("OrdersController.cs", text)
    assert (s.namespace, s.imports, s.global_imports) == ("Orders.Api", ("Orders.Domain",), ("Shared.Kernel",))
    assert s.declares == ("OrderDto", "OrdersController")


def test_csharp_declares_top_level_types_only() -> None:
    text = (
        "namespace Orders.Errors;\n"
        "public static class OrderErrors\n{\n"
        '    public static class Codes { public const string NotFound = "x"; }\n'
        "    private sealed record Hint(string Text);\n"
        "    public static string Code() { var s = new { A = 1 }; return Codes.NotFound; }\n"
        "}\n"
        "public enum OrderState { Open, Closed }\n"
        "public sealed record OrderId(int Value);\n"
    )
    assert extract("OrderErrors.cs", text).declares == ("OrderErrors", "OrderState", "OrderId")


def test_csharp_declares_types_inside_a_block_namespace() -> None:
    text = "namespace Orders\n{\n    public class Order\n    {\n        public class Line {}\n    }\n    interface IOrders {}\n}\n"
    assert extract("Order.cs", text).declares == ("Order", "IOrders")


def test_a_nested_type_name_does_not_link_sibling_files() -> None:
    def errors(name: str) -> str:
        return (
            f"namespace Orders.Errors;\npublic static class {name}\n{{\n"
            '    public static class Codes { public const string NotFound = "x"; }\n'
            "    public static string Code() => Codes.NotFound;\n}\n"
        )

    files = {
        "Errors/OrderErrors.cs": extract("a.cs", errors("OrderErrors")),
        "Errors/LineErrors.cs": extract("b.cs", errors("LineErrors")),
        "Handlers/H.cs": extract(
            "c.cs",
            "using Orders.Errors;\nnamespace Orders.Handlers;\nclass H { string C => OrderErrors.Codes.NotFound; }",
        ),
    }
    edges = build(files, ProjectMaps()).edges
    assert edges.get("Errors/OrderErrors.cs", set()) == set()
    assert edges["Handlers/H.cs"] == {"Errors/OrderErrors.cs"}


def test_pascal_case_of_tags() -> None:
    assert pascal("active-filter-card") == pascal("ActiveFilterCard") == "ActiveFilterCard"


def test_typescript_edges_follow_relative_aliased_and_auto_imports() -> None:
    files = {
        "app/pages/orders.vue": extract("orders.vue", VUE),
        "app/pages/Child.vue": extract("Child.vue", "<template><div/></template>"),
        "app/utils/dates.ts": extract("dates.ts", "export const formatDate = 1"),
        "shared/order.ts": extract("order.ts", "export type Order = {}"),
        "app/components/ActiveFilterCard.vue": extract("x.vue", "<template/>"),
        "app/composables/useOrders.ts": extract("u.ts", "export const useOrders = () => 1"),
        "server/api/orders.ts": extract("o.ts", "type X = ActiveFilterCard; const y = useOrders"),
        "app/utils/table.ts": extract("t.ts", "type Props = ActiveFilterCard"),
    }
    maps = ProjectMaps(
        aliases={"~/": "app/", "#shared/": "shared/"},
        components={"ActiveFilterCard": "app/components/ActiveFilterCard.vue"},
        auto_imports={"useOrders": "app/composables/useOrders"},
        auto_import_excludes=("server/",),
    )
    edges = build(files, maps).edges
    assert edges["app/pages/orders.vue"] == {
        "app/pages/Child.vue", "app/utils/dates.ts", "shared/order.ts",
        "app/components/ActiveFilterCard.vue", "app/composables/useOrders.ts",
    }  # fmt: skip
    assert "server/api/orders.ts" not in edges  # Nitro does not see the app's auto-imports
    assert "app/utils/table.ts" not in edges  # component names resolve in templates only


def test_kotlin_edges_by_import_wildcard_and_same_package() -> None:
    files = {
        "ui/ToursFragment.kt": extract(
            "a.kt",
            "package app.ui\nimport app.db.DBHelper\nimport app.domain.*\nclass ToursFragment { val h = DBHelper(); val t: Tour; val b: Binder }",
        ),
        "ui/Binder.kt": extract("b.kt", "package app.ui\nclass Binder"),
        "db/DBHelper.kt": extract("c.kt", "package app.db\nclass DBHelper"),
        "domain/Tour.kt": extract("d.kt", "package app.domain\ndata class Tour(val id: Int)"),
        "domain/Unused.kt": extract("e.kt", "package app.domain\nclass Unused"),
    }
    assert build(files, ProjectMaps()).edges["ui/ToursFragment.kt"] == {
        "ui/Binder.kt",
        "db/DBHelper.kt",
        "domain/Tour.kt",
    }


def test_csharp_edges_by_visible_namespaces_only() -> None:
    files = {
        "Api/OrdersController.cs": extract(
            "a.cs", "using Orders.Domain;\nnamespace Orders.Api;\nclass OrdersController { Order o; Invoice i; }"
        ),
        "Domain/Order.cs": extract("b.cs", "namespace Orders.Domain;\npublic class Order {}"),
        "Billing/Invoice.cs": extract("c.cs", "namespace Billing;\npublic class Invoice {}"),
    }
    assert build(files, ProjectMaps()).edges["Api/OrdersController.cs"] == {"Domain/Order.cs"}


def test_csharp_qualified_names_and_aliases_are_resolved() -> None:
    files = {
        "Api/A.cs": extract(
            "a.cs",
            "using Inv = Billing.Invoice;\nnamespace Api;\n"
            'class A { Orders.Domain.Order o; Inv i; string Url = "http://Orders.Domain.Order"; }',
        ),
        "Domain/Order.cs": extract("b.cs", "namespace Orders.Domain;\npublic class Order {}"),
        "Billing/Invoice.cs": extract("c.cs", "namespace Billing;\npublic class Invoice {}"),
    }
    assert files["Api/A.cs"].qualified == ("Billing.Invoice", "Orders.Domain.Order")
    assert build(files, ProjectMaps()).edges["Api/A.cs"] == {"Domain/Order.cs", "Billing/Invoice.cs"}


def test_csharp_global_usings_and_references_are_per_project() -> None:
    """A global using in one project is invisible in another; an edge the project references forbid cannot compile."""
    files = {
        "Web/Startup.cs": extract("a.cs", "namespace Web;\nclass Startup { Clock c; Order o; }"),
        "Web/Usings.cs": extract("u.cs", "global using Shared.Time;\nglobal using Domain;"),
        "Domain/Order.cs": extract("b.cs", "namespace Domain;\nclass Order { Clock c; Startup s; }"),
        "Shared/Clock.cs": extract("c.cs", "namespace Shared.Time;\npublic class Clock {}"),
        "Domain/Usings.cs": extract("d.cs", "global using Domain;\nglobal using Web;"),
    }
    projects = {
        "Web": CsProject(usings=(), references=("Domain", "Shared")),
        "Domain": CsProject(usings=(), references=()),
        "Shared": CsProject(usings=(), references=()),
    }
    edges = build(files, ProjectMaps(csharp_projects=projects)).edges
    assert edges["Web/Startup.cs"] == {"Shared/Clock.cs", "Domain/Order.cs"}
    assert edges["Domain/Order.cs"] == set()  # Clock: no using in Domain; Startup: Domain does not reference Web


def test_a_csharp_attribute_is_used_without_its_suffix() -> None:
    files = {
        "Api/Query.cs": extract(
            "a.cs", "using Security;\nnamespace Api;\n[ResourcePermission(1)]\npublic record Query;"
        ),
        "Security/Attr.cs": extract("b.cs", "namespace Security;\npublic class ResourcePermissionAttribute {}"),
    }
    assert build(files, ProjectMaps()).edges["Api/Query.cs"] == {"Security/Attr.cs"}


def test_csproj_usings_count_as_global_usings() -> None:
    files = {
        "Web/Startup.cs": extract("a.cs", "namespace Web;\nclass Startup { Clock c; }"),
        "Shared/Clock.cs": extract("c.cs", "namespace Shared.Time;\npublic class Clock {}"),
    }
    projects = {"Web": CsProject(usings=("Shared.Time",), references=("Shared",)), "Shared": CsProject((), ())}
    assert build(files, ProjectMaps(csharp_projects=projects)).edges["Web/Startup.cs"] == {"Shared/Clock.cs"}


def test_module_by_glob_or_depth() -> None:
    assert module_of("src/features/orders/ui/Page.vue", ("src/features/*",), 1) == "src/features/orders"
    assert module_of("lib/util/x.ts", ("src/features/*",), 1) == "lib"


def test_a_regex_module_joins_the_layer_projects_of_one_domain() -> None:
    domains = (r"re:^Shop\.Domain\.[A-Za-z]+", "Shop.*")
    assert module_of("Shop.Domain.Orders.Application/Handlers/Place.cs", domains, 1) == "Shop.Domain.Orders"
    assert module_of("Shop.Domain.Orders/Order.cs", domains, 1) == "Shop.Domain.Orders"
    assert module_of("Shop.Web/Program.cs", domains, 1) == "Shop.Web"
    assert module_of("x.ts", (), 2) == "."
    vue = "Web/vue/src/domain/Sales/Orders/Page.vue"
    assert module_of(vue, ("Web/vue/src/domain/*/*", "Shop.*"), 1) == "Web/vue/src/domain/Sales/Orders"
    assert module_of("Shop.Domain.X/A.cs", ("Web/vue/src/domain/*/*", "Shop.*"), 1) == "Shop.Domain.X"


def test_tarjan_finds_cycles_only() -> None:
    edges = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}, "e": {"e2"}, "e2": {"e"}}
    assert strongly_connected(edges, edges) == [["a", "b", "c"], ["e", "e2"]]


def graph(pairs: list[tuple[str, str]]) -> Graph:
    g = Graph()
    for a, b in pairs:
        g.add(a, b)
    return g


def test_cycle_names_the_cheapest_cut() -> None:
    g = graph([("orders/a.ts", "billing/b.ts"), ("orders/c.ts", "billing/b.ts"), ("billing/b.ts", "orders/a.ts")])
    module = {f: f.split("/")[0] for f in ("orders/a.ts", "orders/c.ts", "billing/b.ts")}
    [finding] = cycles.detect(g, module)
    assert finding.files == ("billing", "orders")
    assert str(finding.evidence["cut"]).startswith("billing -> orders (1 imports")


LARGE = [
    ("alpha/a.ts", "beta/b.ts"),
    ("beta/b.ts", "gamma/g1.ts"),
    *[(f"gamma/g{i}.ts", f"delta/d{i}.ts") for i in (1, 2, 3)],
    *[(f"delta/d{i}.ts", f"gamma/g{i}.ts") for i in (1, 2, 3)],
    *[(f"gamma/g{i}.ts", "alpha/a.ts") for i in (1, 2, 3)],
]


def test_the_cut_of_a_large_cycle_breaks_every_cycle_in_it() -> None:
    """The lightest edge alone (alpha -> beta) leaves gamma <-> delta: the cut is a set, checked to leave no cycle."""
    module = {f: f.split("/")[0] for pair in LARGE for f in pair}
    [finding] = cycles.detect(graph(LARGE), module)
    assert finding.evidence["cut"] == (
        "alpha -> beta (1 imports, e.g. alpha/a.ts -> beta/b.ts); delta -> gamma (3 imports, e.g. delta/d1.ts -> gamma/g1.ts)"
    )
    assert finding.evidence["cut_imports"] == 4


def test_the_cut_prefers_a_forbidden_edge() -> None:
    """shared -> orders is forbidden and heavier; cutting the allowed orders -> shared would keep the violation."""
    g = graph([("shared/f.ts", "orders/a.ts"), ("shared/t.ts", "orders/b.ts"), ("orders/a.ts", "shared/d.ts")])
    module = {f: f.split("/")[0] for f in ("shared/f.ts", "shared/t.ts", "shared/d.ts", "orders/a.ts", "orders/b.ts")}
    forbidden_edges = {("shared/f.ts", "orders/a.ts"), ("shared/t.ts", "orders/b.ts")}
    [finding] = cycles.detect(g, module, forbidden=forbidden_edges)
    assert str(finding.evidence["cut"]).startswith("shared -> orders (2 imports, forbidden")


def test_cycle_names_the_edges_of_the_files_in_focus() -> None:
    """In a hook the edited file's own imports into the cycle matter, not the cheapest cut somewhere else."""
    g = graph([("orders/a.ts", "billing/b.ts"), ("orders/c.ts", "billing/b.ts"), ("billing/b.ts", "orders/a.ts")])
    module = {f: f.split("/")[0] for f in ("orders/a.ts", "orders/c.ts", "billing/b.ts")}
    [finding] = cycles.detect(g, module, focus={"orders/c.ts"})
    assert finding.evidence["edited"] == "orders -> billing (orders/c.ts -> billing/b.ts)"
    [without] = cycles.detect(g, module)
    assert "edited" not in without.evidence


def test_forbidden_dependency_is_one_finding_per_edge() -> None:
    g = graph([("ui/A.kt", "db/D.kt"), ("ui/A.kt", "db/E.kt"), ("ui/A.kt", "ui/B.kt")])
    found = forbidden.detect(g, (Forbid("ui/*", "db/*", "UI must not touch the database"),))
    assert [f.files for f in found] == [("ui/A.kt", "db/D.kt"), ("ui/A.kt", "db/E.kt")]
    assert found[0].principle == "UI must not touch the database"


def test_hub_needs_both_directions() -> None:
    pairs = [(f"in{i}", "hub") for i in range(8)] + [("hub", f"out{i}") for i in range(8)]
    pairs += [(f"in{i}", "sink") for i in range(8)]
    assert [f.files for f in hubs.detect(graph(pairs))] == [("hub",)]


def test_misplaced_file_works_with_another_module_in_both_directions() -> None:
    pairs = [("orders/Lost.ts", f"billing/b{i}.ts") for i in range(8)] + [("orders/Lost.ts", "orders/x.ts")]
    pairs += [(f"billing/c{i}.ts", "orders/Lost.ts") for i in range(4)]
    module = {f: f.split("/")[0] for p in pairs for f in p}
    [finding] = misplaced.detect(graph(pairs), module)
    assert finding.files == ("orders/Lost.ts",)
    assert finding.evidence["belongs_to"] == "billing"


def test_a_layer_above_is_not_misplaced() -> None:
    pairs = [("app/Service.ts", f"domain/e{i}.ts") for i in range(12)]
    module = {f: f.split("/")[0] for p in pairs for f in p}
    assert misplaced.detect(graph(pairs), module) == []


def test_the_text_report_shortens_a_long_cut() -> None:
    """A hook message goes to the model: a cut of 19 dependencies would bury the line that matters."""
    parts = "; ".join(f"m{i} -> m{i + 1} (1 imports, e.g. m{i}/a.ts -> m{i + 1}/b.ts)" for i in range(12))
    finding = Finding("cycle", ("src/m0", "src/m1"), 1.0, "p", {"cut": parts, "cut_imports": 12}, Kind.RULE)
    report = Report("r", HistorySummary(0, 0, 0, 0, False), StructureSummary(2, 2, 2), (finding,), ())
    lines = text.render(report, [finding], 10, brief=True).splitlines()
    assert "          m7 -> m8 (1 imports, e.g. m7/a.ts -> m8/b.ts)" in lines
    assert "          m8 -> m9 (1 imports, e.g. m8/a.ts -> m9/b.ts)" not in lines
    assert lines[-1] == "          … 4 more in --json"
