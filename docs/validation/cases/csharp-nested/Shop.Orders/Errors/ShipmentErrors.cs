namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of shipment operations.</summary>
public static class ShipmentErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Shipment.NotFound";
        public const string Changed = "Orders.Shipment.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Shipment not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Shipment changed while writing.");
}
