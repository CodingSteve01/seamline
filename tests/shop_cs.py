"""Synthetic C# sources of a small shop, shared by the tests of the cross-file rules."""

from __future__ import annotations

BASE = """using System;

namespace Shop.Invoices;

public abstract class InvoiceGenerator
{
    protected abstract void Validate(Order order);

    protected virtual Address ResolveAddress(Order order) => order.Customer.Address;

    public Invoice Generate(Order order)
    {
        Validate(order);
        return new Invoice(order.Id, ResolveAddress(order));
    }
}
"""

VALIDATE = """    protected override void Validate(Order order)
    {
        if (order.Lines.Count == 0)
        {
            throw new InvalidOperationException("An invoice needs at least one line.");
        }
        if (order.Customer == null)
        {
            throw new InvalidOperationException("An invoice needs a customer.");
        }
    }
"""

ADDRESS = """    protected override Address ResolveAddress(Order order) =>
        order.Customer.BillingAddress ?? order.Customer.Address ?? throw new InvalidOperationException("none");
"""


def generator(name: str, validate: str = VALIDATE, address: str = ADDRESS, extra: str = "") -> str:
    return f"""using System;

namespace Shop.Invoices;

[Generator("{name}")]
public sealed class {name}InvoiceGenerator : InvoiceGenerator, IDisposable
{{
    private readonly ITaxTable _taxes = new TaxTable {{ Rate = 19 }};

{validate}
{address}
    public void Dispose() {{ }}
{extra}}}
"""


OTHER_VALIDATE = """    protected override void Validate(Order order)
    {
        if (order.ExportLicence == null) throw new InvalidOperationException("Export needs a licence.");
    }
"""

STATIC_HELPERS = """namespace Shop.Pricing;

public static class PriceHelper
{
    public static decimal PriceLines(Order order, ITaxCalculator taxes, int digits = 2)
    {
        return Math.Round(order.Lines.Sum(l => taxes.Gross(l.Net)), digits);
    }

    private static string Format(decimal amount,
        IFormatProvider provider) => amount.ToString(provider);

    public static Order Reload(this IOrderRepository orders, Order order) => orders.Find(order.Id);

    public decimal Instance(IOrderService orders) => orders.Total();

    internal static void Ship(
        Order order,
        [NotNull] IShippingService? shipping,
        IList<IOrderService> others)
    {
        shipping.Send(order);
    }
}
"""


def exporter(kind: str, extra: str = "") -> str:
    """Two exporters that differ in their names only: the copy the sibling-classes rule is for."""
    return f"""namespace Shop.Export;

public class {kind}OrderExporter : OrderExporter
{{
    public {kind}OrderExporter(IClock clock) : base(clock) {{ }}

    public override string Header => "{kind}";

    protected override string Line(OrderLine line)
    {{
        var price = line.Quantity * line.{kind}Price;
        return $"{{line.Sku}};{{line.Quantity}};{{price}}";
    }}

    protected override IEnumerable<OrderLine> Select(Order order)
    {{
        return order.Lines.Where(l => l.Category == Category.{kind}).OrderBy(l => l.Sku);
    }}

    public string Footer(Order order)
    {{
        var total = order.Lines.Sum(l => l.Quantity * l.{kind}Price);
        return $"total;{{total}};{{order.Currency}}";
    }}
{extra}}}
"""


EXPORTER_BASE = """namespace Shop.Export;

public abstract class OrderExporter
{
    protected OrderExporter(IClock clock) { }
    public abstract string Header { get; }
    protected abstract string Line(OrderLine line);
    protected abstract IEnumerable<OrderLine> Select(Order order);
}
"""

PRICING = """namespace Shop.Pricing;

public sealed class DiscountRule
{
    public void Apply(Order order, ICouponBook coupons)
    {
        foreach (var line in order.Lines)
        {
            var coupon = coupons.Find(order.Customer, line.Sku);
            if (coupon == null)
            {
                continue;
            }
            var discount = coupon.Percent / 100m * line.Net;
            if (discount > line.Net)
            {
                discount = line.Net;
            }
            line.Discount = Math.Round(discount, 2, MidpointRounding.AwayFromZero);
            line.Net -= line.Discount;
            order.Log.Add($"{line.Sku}: {coupon.Code} -{line.Discount}");
        }
        order.Total = order.Lines.Sum(l => l.Net);
    }
}
"""

# The same rule, copied: another type name, another rounding constant and one more statement in the middle.
PRICING_COPY = """namespace Shop.Pricing.Checkout;

public sealed class CheckoutDiscounts
{
    private readonly ICouponBook _coupons;

    public CheckoutDiscounts(ICouponBook coupons) { _coupons = coupons; }

    public void Recalculate(Basket order)
    {
        foreach (var line in order.Lines)
        {
            var coupon = _coupons.Find(order.Customer, line.Sku);
            if (coupon == null)
            {
                continue;
            }
            order.Seen.Add(coupon.Code);
            var discount = coupon.Percent / 100m * line.Net;
            if (discount > line.Net)
            {
                discount = line.Net;
            }
            line.Discount = Math.Round(discount, 4, MidpointRounding.AwayFromZero);
            line.Net -= line.Discount;
            order.Log.Add($"{line.Sku}: {coupon.Code} -{line.Discount}");
        }
        order.Total = order.Lines.Sum(l => l.Net);
    }
}
"""

SHORT_COPY = """namespace Shop.Pricing;

public sealed class Rounding
{
    public decimal Round(decimal discount, OrderLine line)
    {
        if (discount > line.Net)
        {
            discount = line.Net;
        }
        return Math.Round(discount, 2, MidpointRounding.AwayFromZero);
    }
}
"""
