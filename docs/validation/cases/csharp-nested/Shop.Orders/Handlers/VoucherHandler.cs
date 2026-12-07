using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class VoucherHandler
{
    public Error? Check(bool exists) => exists ? null : VoucherErrors.NotFound;
}
