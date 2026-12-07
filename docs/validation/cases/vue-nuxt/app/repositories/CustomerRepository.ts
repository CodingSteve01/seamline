export class CustomerRepository {
  save(model: object) {
    return $fetch('/api/customers', { method: 'POST', body: model })
  }
}
