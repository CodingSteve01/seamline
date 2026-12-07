namespace Shop.Orders;

public sealed record Error(string Code, string Message)
{
    public static Error Conflict(string code, string message) => new(code, message);
}
