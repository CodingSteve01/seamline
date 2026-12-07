using Shop.Orders.Errors;

namespace Shop.Orders.Handlers;

public sealed class InvoiceHandler
{
    public Error? Check(bool exists) => exists ? null : InvoiceErrors.NotFound;
}
