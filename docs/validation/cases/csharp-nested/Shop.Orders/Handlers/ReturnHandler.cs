using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class ReturnHandler
{
    public Error? Check(bool exists) => exists ? null : ReturnErrors.NotFound;
}
