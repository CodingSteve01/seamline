export const useApi = (url: string) => useFetch(url, { headers: { 'x-client': 'web' } })
