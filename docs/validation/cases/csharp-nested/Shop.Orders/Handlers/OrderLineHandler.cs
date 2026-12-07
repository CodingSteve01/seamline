using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class OrderLineHandler
{
    public Error? Check(bool exists) => exists ? null : OrderLineErrors.NotFound;
}
