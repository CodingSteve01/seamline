namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of invoice operations.</summary>
public static class InvoiceErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Invoice.NotFound";
        public const string Changed = "Orders.Invoice.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Invoice not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Invoice changed while writing.");
}
