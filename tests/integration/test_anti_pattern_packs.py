"""Shipped anti-pattern rules: every case pairs code a rule must find with similar code it must leave alone.

The examples are a small shop (orders, invoices). Each fixture puts the hit on a known line, so a rule that matches
too much shows up as an extra (rule, file, line) and one that matches too little as a missing one.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from seamline.adapters import rules
from tests.conftest import Repo

pytestmark = pytest.mark.skipif(
    shutil.which("ast-grep") is None and shutil.which("sg") is None, reason="ast-grep not installed"
)

ENTRIES = ", ".join(f"e{i}" for i in range(16))
FEW = ", ".join(f"e{i}" for i in range(15))

GOD_COMPOSABLE = f"""export function useOrders() {{
  const order = ref(null)
  return {{ {ENTRIES} }}
}}
export const useInvoices = () => {{
  return {{ {ENTRIES} }}
}}
export function useLines() {{
  return {{ {FEW} }}
}}
function helper() {{
  return {{ {ENTRIES} }}
}}
"""

FLAG_PROPS = """<script setup lang="ts">
const props = defineProps<{
  rows: Order[]
  editable: boolean
  selectable: boolean
  multiSelect?: boolean
  showPager: boolean
  stickyHeader: boolean
}>()
</script>
"""

MODE_PROP = """<script setup lang="ts">
defineProps<{ rows: Order[]; mode: string }>()
</script>
"""

FEW_FLAGS = """<script setup lang="ts">
defineProps<{ rows: Order[]; readonly: boolean; changed?: boolean }>()
</script>
"""

EVENTS = """<script setup lang="ts">
const emit = defineEmits<{
  (e: 'editTiers', id: string): void
  (e: 'buttonClicked'): void
  (e: 'row-click'): void
  (e: 'click'): void
}>()
defineEmits(['submitOrder', 'onAnyAction'])
</script>
"""

WATCHERS = """export function useTotals(lines: Ref<Line[]>, filter: Ref<string>) {
  const total = ref(0)
  const page = ref(1)
  watch(lines, (now) => {
    total.value = now.reduce((sum, l) => sum + l.net, 0)
  })
  watch(filter, () => {
    page.value = 1
  })
  watchEffect(() => {
    total.value = lines.value.length
  })
  watch(lines, () => {
    total.value = 0
    log('changed')
  })
  return { total, page }
}
"""

STATUS_WRITE = """export function useSubmit(order: Ref<Order>) {
  async function submit() {
    await $fetch(`/api/orders/${order.value.id}`, { method: 'PUT', body: { ...order.value, status: 'submitted' } })
  }
  async function rename(name: string) {
    await $fetch(`/api/orders/${order.value.id}`, { method: 'PUT', body: { ...order.value, name } })
    await $fetch('/api/orders/submit', { method: 'POST', body: { id: order.value.id, status: 'submitted' } })
  }
  return { submit, rename }
}
"""

BYPASS = """export async function loadOrder(id: string) {
  const order = await $fetch(`https://erp.example.com/orders/${id}`)
  const lines = await $fetch(`/api/orders/${id}/lines`)
  const { data } = await useFetch('http://localhost:5000/invoices')
  return { order, lines, data }
}
"""

BFF_ROUTE = """export default defineEventHandler(async (event) => {
  const order = await backend.get(event)
  if (order.status === 'approved') throw createError({ statusCode: 409 })
  if (order.response.status === 404) throw createError({ statusCode: 404 })
  const net = Math.round(order.gross * 0.81)
  return { ...order, net }
})
"""

VALIDATION = """<script setup lang="ts">
const parsed = orderSchema.parse(props.order)
const safe = OrderSchema.safeParse(props.order)
const inline = z.object({ id: z.string() }).parse(props.order)
const json = JSON.parse(props.raw)
const when = Date.parse(props.date)
</script>
"""

LOADING = """export function useOrder() {
  const isLoading = ref(false)
  async function load() {
    isLoading.value = true
    try {
      await $fetch('/api/orders')
      isLoading.value = false
    } catch (error) {
      isLoading.value = false
    }
  }
  async function save() {
    isLoading.value = true
    try {
      await $fetch('/api/orders', { method: 'POST' })
    } finally {
      isLoading.value = false
    }
  }
  async function reload() {
    isLoading.value = true
    await $fetch('/api/orders')
    isLoading.value = false
  }
  return { load, save, reload }
}
"""

RETRY = """export const submitOrder = (id: string) =>
  $fetch('/api/orders/submit', { method: 'POST', body: { id }, retry: 3 })
export const loadOrder = (id: string) => $fetch(`/api/orders/${id}`, { method: 'GET', retry: 3 })
export const cancelOrder = (id: string) =>
  $fetch('/api/orders/cancel', { method: 'POST', body: { id }, retry: 0 })
"""

VUE_FILES = {
    "app/composables/useOrders.ts": GOD_COMPOSABLE,
    "app/components/OrderTable.vue": FLAG_PROPS,
    "app/components/OrderGrid.vue": MODE_PROP,
    "app/components/OrderRow.vue": FEW_FLAGS,
    "app/components/OrderActions.vue": EVENTS,
    "app/composables/useTotals.ts": WATCHERS,
    "app/components/OrderForm.vue": VALIDATION,
    "app/composables/useOrder.ts": LOADING,
}

VUE_HITS = {
    ("god-composable", "app/composables/useOrders.ts", 3),
    ("god-composable", "app/composables/useOrders.ts", 6),
    ("flag-props", "app/components/OrderTable.vue", 2),
    ("flag-props", "app/components/OrderGrid.vue", 2),
    ("event-named-after-click", "app/components/OrderActions.vue", 4),
    ("event-named-after-click", "app/components/OrderActions.vue", 5),
    ("event-named-after-click", "app/components/OrderActions.vue", 8),
    ("derived-state-in-watch", "app/composables/useTotals.ts", 4),
    ("derived-state-in-watch", "app/composables/useTotals.ts", 10),
    ("validation-in-component", "app/components/OrderForm.vue", 2),
    ("validation-in-component", "app/components/OrderForm.vue", 3),
    ("validation-in-component", "app/components/OrderForm.vue", 4),
    ("loading-reset-outside-finally", "app/composables/useOrder.ts", 7),
    ("loading-reset-outside-finally", "app/composables/useOrder.ts", 23),
}

NUXT_FILES = {
    "app/composables/useSubmit.ts": STATUS_WRITE,
    "app/services/orders.ts": BYPASS,
    "server/api/orders/[id].put.ts": BFF_ROUTE,
    "app/services/submit.ts": RETRY,
}

NUXT_HITS = {
    ("client-sets-status", "app/composables/useSubmit.ts", 3),
    ("request-bypasses-bff", "app/services/orders.ts", 2),
    ("request-bypasses-bff", "app/services/orders.ts", 4),
    ("bff-decides-business-rule", "server/api/orders/[id].put.ts", 3),
    ("bff-decides-business-rule", "server/api/orders/[id].put.ts", 5),
    ("write-retried", "app/services/submit.ts", 2),
}

ORDER_CS = """namespace Shop.Domain.Orders;

public class Order
{
    public double Total { get; set; }
    public float Discount;
    public decimal NetPrice { get; private set; }
    public double Weight { get; set; }
    public double? GrossAmount { get; init; }
    public List<OrderLine> Lines { get; set; } = new();
    public IReadOnlyList<OrderLine> Items => lines;
    private readonly List<OrderLine> lines = new();
    internal ICollection<Invoice> Invoices { get; } = new List<Invoice>();
}
"""

DTO_CS = """namespace Shop.Api.Orders;

public class OrderDto
{
    public List<OrderLineDto> Lines { get; set; } = new();
}
"""

CSHARP_FILES = {"src/Shop.Domain/Orders/Order.cs": ORDER_CS, "src/Shop.Api/Orders/OrderDto.cs": DTO_CS}

CSHARP_HITS = {
    ("money-as-floating-point", "src/Shop.Domain/Orders/Order.cs", 5),
    ("money-as-floating-point", "src/Shop.Domain/Orders/Order.cs", 6),
    ("money-as-floating-point", "src/Shop.Domain/Orders/Order.cs", 9),
    ("aggregate-exposes-mutable-collection", "src/Shop.Domain/Orders/Order.cs", 10),
}


def found(repo: Repo, files: dict[str, str], pack: str, ids: set[str]) -> set[tuple[str, str, int]]:
    for path, text in files.items():
        repo.write(path, text)
    repo.commit("feat: shop")
    return {(m.rule, m.path, m.line) for m in rules.run(repo.path, list(files), [pack]) if m.rule in ids}


@pytest.mark.parametrize("pack", ["vue", "vue-nuxt"])
def test_vue_rules_find_the_anti_patterns_and_leave_the_look_alikes(repo: Repo, pack: str) -> None:
    assert found(repo, VUE_FILES, pack, {rule for rule, _, _ in VUE_HITS}) == VUE_HITS


def test_nuxt_rules_find_writes_and_decisions_at_the_wrong_place(repo: Repo) -> None:
    assert found(repo, NUXT_FILES, "vue-nuxt", {rule for rule, _, _ in NUXT_HITS}) == NUXT_HITS


def test_csharp_rules_find_money_as_floats_and_open_aggregates_in_the_domain(repo: Repo) -> None:
    assert found(repo, CSHARP_FILES, "csharp", {rule for rule, _, _ in CSHARP_HITS}) == CSHARP_HITS


def severity_of_every_rule(packs: tuple[str, ...]) -> dict[str, str]:
    root = Path(rules.__file__).resolve().parent.parent / "packs"
    severities: dict[str, str] = {}
    for pack in packs:
        for rule in (root / pack).glob("*.yml"):
            fields = dict(re.findall(r"^(id|severity): (.+)$", rule.read_text(encoding="utf-8"), re.M))
            severities[fields["id"]] = fields["severity"]
    return severities


def test_the_new_rules_are_signals() -> None:
    """They rest on names and conventions, so none of them blocks on its own."""
    severities = severity_of_every_rule(("vue", "vue-nuxt", "csharp"))
    new = {r for r, _, _ in VUE_HITS | NUXT_HITS | CSHARP_HITS}
    assert {severities.get(r) for r in new} == {"warning"}
