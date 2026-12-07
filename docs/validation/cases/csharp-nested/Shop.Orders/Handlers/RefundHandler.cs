using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class RefundHandler
{
    public Error? Check(bool exists) => exists ? null : RefundErrors.NotFound;
}
