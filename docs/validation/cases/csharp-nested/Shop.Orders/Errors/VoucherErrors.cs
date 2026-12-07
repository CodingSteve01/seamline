namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of voucher operations.</summary>
public static class VoucherErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Voucher.NotFound";
        public const string Changed = "Orders.Voucher.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Voucher not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Voucher changed while writing.");
}
