namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of basket operations.</summary>
public static class BasketErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Basket.NotFound";
        public const string Changed = "Orders.Basket.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Basket not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Basket changed while writing.");
}
