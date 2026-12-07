namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of refund operations.</summary>
public static class RefundErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Refund.NotFound";
        public const string Changed = "Orders.Refund.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Refund not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Refund changed while writing.");
}
