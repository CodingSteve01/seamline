import { taxRate } from '../billing/tax'

export const orderTotal = (id: string) => id.length * (1 + taxRate())
