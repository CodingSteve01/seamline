namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of delivery operations.</summary>
public static class DeliveryErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Delivery.NotFound";
        public const string Changed = "Orders.Delivery.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Delivery not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Delivery changed while writing.");
}
