const cache = ref<Record<string, unknown>>({})
export const useCache = () => cache
