using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class PaymentHandler
{
    public Error? Check(bool exists) => exists ? null : PaymentErrors.NotFound;
}
