function readCookie(cookieName) {
  const cookiePrefix = `${cookieName}=`
  const matchingCookie = document.cookie.split('; ').find((cookie) => cookie.startsWith(cookiePrefix))
  return matchingCookie ? decodeURIComponent(matchingCookie.slice(cookiePrefix.length)) : ''
}

export const readCsrfToken = () => readCookie('csrftoken')

export async function fetchJson(apiPath, searchParams) {
  const requestUrl = searchParams ? `${apiPath}?${new URLSearchParams(searchParams)}` : apiPath
  const apiResponse = await fetch(requestUrl, { credentials: 'same-origin' })
  if (!apiResponse.ok) throw new Error(`${apiPath}: ${apiResponse.status}`)
  return apiResponse.json()
}

export async function signOut() {
  await fetch('/_allauth/browser/v1/auth/session', {
    method: 'DELETE',
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': readCsrfToken() }
  })
}

const SIGN_IN_ERROR_PARAMS = ['error', 'error_process']

// a relative path: allauth only returns to this site, and sign-in errors of earlier attempts are dropped
function returnPathAfterSignIn() {
  const currentParams = new URLSearchParams(window.location.search)
  SIGN_IN_ERROR_PARAMS.forEach((errorParam) => currentParams.delete(errorParam))
  const returnPath = window.location.pathname === '/login' ? '/' : window.location.pathname
  return currentParams.size ? `${returnPath}?${currentParams}` : returnPath
}

export function signInWith(provider) {
  const providerForm = document.createElement('form')
  providerForm.method = 'POST'
  providerForm.action = '/_allauth/browser/v1/auth/provider/redirect'
  const formFields = {
    provider,
    process: 'login',
    callback_url: returnPathAfterSignIn(),
    csrfmiddlewaretoken: readCsrfToken()
  }
  for (const [fieldName, fieldValue] of Object.entries(formFields)) {
    const hiddenInput = document.createElement('input')
    hiddenInput.type = 'hidden'
    hiddenInput.name = fieldName
    hiddenInput.value = fieldValue
    providerForm.appendChild(hiddenInput)
  }
  document.body.appendChild(providerForm)
  providerForm.submit()
}
