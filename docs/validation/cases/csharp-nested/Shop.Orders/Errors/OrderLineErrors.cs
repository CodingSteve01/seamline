namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of orderline operations.</summary>
public static class OrderLineErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.OrderLine.NotFound";
        public const string Changed = "Orders.OrderLine.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "OrderLine not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "OrderLine changed while writing.");
}
