import { orderTotal } from '../orders/order'

export const invoiceTotal = (id: string) => orderTotal(id) * 1.19
