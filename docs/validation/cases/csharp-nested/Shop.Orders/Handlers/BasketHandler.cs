using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class BasketHandler
{
    public Error? Check(bool exists) => exists ? null : BasketErrors.NotFound;
}
