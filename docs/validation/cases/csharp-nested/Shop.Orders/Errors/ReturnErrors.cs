namespace Shop.Orders.Errors;

/// <summary>The failure vocabulary of return operations.</summary>
public static class ReturnErrors
{
    public static class Codes
    {
        public const string NotFound = "Orders.Return.NotFound";
        public const string Changed = "Orders.Return.Changed";
    }

    public static readonly Error NotFound = Error.Conflict(Codes.NotFound, "Return not found.");
    public static readonly Error Changed = Error.Conflict(Codes.Changed, "Return changed while writing.");
}
