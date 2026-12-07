export interface OrderEntity {
  id: string
  customerId: string
  createdAt: Date
  updatedAt: Date
  status: string
  total: number
  currency: string
  note: string | null
  lines: number
  weight: number
  deliveryDate: Date | null
  invoiceId: string | null
}
