using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class DeliveryHandler
{
    public Error? Check(bool exists) => exists ? null : DeliveryErrors.NotFound;
}
