<template>
  <section class="owner-page">
    <h1>Account</h1>

    <dl v-if="account" class="account-facts" data-testid="account-facts">
      <dt>Name</dt>
      <dd>{{ account.display_name }}</dd>
      <dt>Member since</dt>
      <dd>{{ new Date(account.created_at).toLocaleDateString() }}</dd>
      <dt>Signs in with</dt>
      <dd>
        <span v-if="!account.sign_in_accounts.length" class="sign-in-email">no linked sign-in account</span>
        <ul v-else class="sign-in-accounts">
          <li v-for="signInAccount in account.sign_in_accounts" :key="signInAccount.provider">
            <i :class="`pi pi-${signInAccount.provider}`" /> {{ PROVIDER_NAMES[signInAccount.provider] }}
            <span class="sign-in-email">{{ signInAccount.email || 'no email shared' }}</span>
          </li>
        </ul>
      </dd>
      <dt>Devices</dt>
      <dd data-testid="device-count">
        {{ account.device_count }}
      </dd>
      <dt>Local views</dt>
      <dd data-testid="local-view-count">
        {{ account.local_view_count }}
      </dd>
    </dl>

    <section v-if="account" class="danger-zone">
      <h2>Delete account</h2>
      <p>Deletes the account and everything that belongs to it. This cannot be undone.</p>
      <Button label="Delete account" icon="pi pi-trash" severity="danger" @click="startDeletion" />
    </section>

    <Dialog v-model:visible="isDeletionDialogVisible" modal header="Delete account" class="confirm-dialog">
      <template v-if="deletionStep === 1">
        <p>This deletes:</p>
        <ul>
          <li>your account,</li>
          <li>{{ countedNoun(account.device_count, 'device') }} with all their counts, zones, snapshots and reports,</li>
          <li>{{ countedNoun(account.local_view_count, 'local view') }}.</li>
        </ul>
        <p>Your paired devices stop reporting.</p>
      </template>
      <template v-else>
        <label for="confirm-account-deletion">Type <strong>{{ DELETION_PHRASE }}</strong> to confirm</label>
        <InputText id="confirm-account-deletion" v-model="typedConfirmation" class="confirm-input" />
        <Message v-if="deletionErrorText" severity="error">
          {{ deletionErrorText }}
        </Message>
      </template>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="isDeletionDialogVisible = false" />
        <Button v-if="deletionStep === 1" label="Continue" severity="danger" outlined @click="deletionStep = 2" />
        <Button
          v-else label="Delete everything" severity="danger" :disabled="!isDeletionConfirmed" :loading="isDeleting"
          @click="deleteAccount"
        />
      </template>
    </Dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { fetchJson, sendJson } from '../api'
import { loadSession } from '../session'
import { PROVIDER_NAMES } from '../sign_in_providers'
import { siteNoticeText } from '../site_notice'

const DELETION_PHRASE = 'delete my account'

const router = useRouter()
const account = ref(null)
const isDeletionDialogVisible = ref(false)
const deletionStep = ref(1)
const typedConfirmation = ref('')
const isDeleting = ref(false)
const deletionErrorText = ref('')

const isDeletionConfirmed = computed(() => typedConfirmation.value.trim().toLowerCase() === DELETION_PHRASE)
const countedNoun = (count, noun) => `${count} ${noun}${count === 1 ? '' : 's'}`

const startDeletion = () => {
  deletionStep.value = 1
  typedConfirmation.value = ''
  deletionErrorText.value = ''
  isDeletionDialogVisible.value = true
}

async function deleteAccount() {
  isDeleting.value = true
  try {
    await sendJson('DELETE', '/api/v1/me')
  } catch {
    deletionErrorText.value = 'Deleting failed, nothing was deleted. Try again.'
    isDeleting.value = false
    return
  }
  siteNoticeText.value = 'Your account and all its data were deleted.'
  await loadSession()
  router.push('/')
}

onMounted(async () => {
  account.value = await fetchJson('/api/v1/me')
})
</script>

<style scoped>
.account-facts { display: grid; grid-template-columns: max-content 1fr; gap: 0.5rem 1.5rem; margin: 0; }
.account-facts dt { color: var(--lane-muted); }
.account-facts dd { margin: 0; }
.sign-in-accounts { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.25rem; }
.sign-in-email { color: var(--lane-muted); margin-left: 0.5rem; }
.confirm-dialog { width: min(32rem, calc(100vw - 2rem)); }
.confirm-input { width: 100%; margin-top: 0.5rem; }
</style>
