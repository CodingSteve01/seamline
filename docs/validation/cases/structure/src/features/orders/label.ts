import { isoDate } from '../../shared/date'

export const orderLabel = (id: string) => `${id} ${isoDate(new Date())}`
