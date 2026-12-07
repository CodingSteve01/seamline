namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of order operations.</summary>
public static class OrderErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Order.NotFound";
        public const string Changed = "Orders.Order.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Order not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Order changed while writing.");
}
