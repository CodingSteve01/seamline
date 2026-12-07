export function readMoney(text: string, locale: string): number | null {
  const raw = text.trim()
  if (raw.length === 0) {
    return null
  }
  const decimal = locale.startsWith('de') ? ',' : '.'
  const grouping = decimal === ',' ? '.' : ','
  const clean = raw.split(grouping).join('').replace(decimal, '.')
  const value = Number.parseFloat(clean)
  if (Number.isNaN(value)) {
    return null
  }
  return Math.round(value * 100) / 100
}

export function showMoney(value: number, locale: string, currency: string): string {
  const formatter = new Intl.NumberFormat(locale, { style: 'currency', currency, minimumFractionDigits: 2 })
  const parts = formatter.formatToParts(value)
  const sign = parts.find((part) => part.type === 'minusSign')
  const body = parts.filter((part) => part.type !== 'minusSign').map((part) => part.value).join('')
  return sign ? `-${body}` : body
}

export function addMoney(values: Array<number | null>): number {
  let total = 0
  for (const value of values) {
    if (value === null) {
      continue
    }
    total += value
  }
  return Math.round(total * 100) / 100
}
