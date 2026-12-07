using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class ShipmentHandler
{
    public Error? Check(bool exists) => exists ? null : ShipmentErrors.NotFound;
}
