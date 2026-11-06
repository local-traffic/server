function readCookie(cookieName) {
  const cookiePrefix = `${cookieName}=`
  const matchingCookie = document.cookie.split('; ').find((cookie) => cookie.startsWith(cookiePrefix))
  return matchingCookie ? decodeURIComponent(matchingCookie.slice(cookiePrefix.length)) : ''
}

export const readCsrfToken = () => readCookie('csrftoken')

export class ApiError extends Error {
  constructor(apiPath, httpStatus, errorAnswer) {
    super(errorAnswer.message || `${apiPath}: ${httpStatus}`)
    this.httpStatus = httpStatus
  }
}

export const isOwnerPagePath = (pagePath) => /^\/me(\/|$)/.test(pagePath)

export const signInPathReturningTo = (returnPath) => `/login?next=${encodeURIComponent(returnPath)}`

async function readApiAnswer(apiPath, apiResponse) {
  if (apiResponse.status === 401 && isOwnerPagePath(window.location.pathname)) {
    window.location.assign(signInPathReturningTo(window.location.pathname))
  }
  if (!apiResponse.ok) throw new ApiError(apiPath, apiResponse.status, await apiResponse.json().catch(() => ({})))
  return apiResponse.status === 204 ? null : apiResponse.json()
}

export async function fetchJson(apiPath, searchParams) {
  const requestUrl = searchParams ? `${apiPath}?${new URLSearchParams(searchParams)}` : apiPath
  return readApiAnswer(apiPath, await fetch(requestUrl, { credentials: 'same-origin' }))
}

export async function sendJson(httpMethod, apiPath, requestBody) {
  const apiResponse = await fetch(apiPath, {
    method: httpMethod,
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': readCsrfToken() },
    body: requestBody === undefined ? undefined : JSON.stringify(requestBody)
  })
  return readApiAnswer(apiPath, apiResponse)
}

export async function signOut() {
  await fetch('/_allauth/browser/v1/auth/session', {
    method: 'DELETE',
    credentials: 'same-origin',
    headers: { 'X-CSRFToken': readCsrfToken() }
  })
}

const SIGN_IN_ERROR_PARAMS = ['error', 'error_process']

const isRelativePath = (candidatePath) => /^\/(?![/\\])/.test(candidatePath || '')

// a relative path: allauth only returns to this site, and sign-in errors of earlier attempts are dropped
function returnPathAfterSignIn() {
  const currentParams = new URLSearchParams(window.location.search)
  if (window.location.pathname === '/login') {
    const requestedPath = currentParams.get('next')
    return isRelativePath(requestedPath) ? requestedPath : '/'
  }
  SIGN_IN_ERROR_PARAMS.forEach((errorParam) => currentParams.delete(errorParam))
  return currentParams.size ? `${window.location.pathname}?${currentParams}` : window.location.pathname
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
