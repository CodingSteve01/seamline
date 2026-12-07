namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of payment operations.</summary>
public static class PaymentErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Payment.NotFound";
        public const string Changed = "Orders.Payment.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Payment not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Payment changed while writing.");
}
