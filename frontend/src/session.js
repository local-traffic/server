import { ref } from 'vue'
import { fetchJson } from './api'

export const session = ref({ is_signed_in: false, display_name: null, is_staff: false, providers: [] })

export async function loadSession() {
  session.value = await fetchJson('/api/v1/session')
  return session.value
}
