using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class OrderHandler
{
    public Error? Check(bool exists) => exists ? null : OrderErrors.NotFound;
}
