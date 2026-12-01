export function supportsPasskeys() {
  return window.isSecureContext && typeof window.PublicKeyCredential === 'function' && !!navigator.credentials
}

function decode(value) {
  return Uint8Array.from(atob(value.replace(/-/g, '+').replace(/_/g, '/')), char => char.charCodeAt(0))
}

function encode(value) {
  return btoa(String.fromCharCode(...new Uint8Array(value))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function credentialList(list) {
  return list?.map(credential => ({ ...credential, id: decode(credential.id) }))
}

function common(credential) {
  return {
    id: credential.id,
    rawId: encode(credential.rawId),
    type: credential.type,
  }
}

export async function createPasskey(options, signal) {
  const publicKey = {
    ...options,
    challenge: decode(options.challenge),
    user: { ...options.user, id: decode(options.user.id) },
    excludeCredentials: credentialList(options.excludeCredentials),
  }
  const credential = await navigator.credentials.create({ publicKey, signal })
  if (!credential) throw new DOMException('', 'NotAllowedError')
  return {
    ...common(credential),
    response: {
      clientDataJSON: encode(credential.response.clientDataJSON),
      attestationObject: encode(credential.response.attestationObject),
    },
  }
}

export async function getPasskey(options, signal) {
  const publicKey = {
    ...options,
    challenge: decode(options.challenge),
    allowCredentials: credentialList(options.allowCredentials),
  }
  const credential = await navigator.credentials.get({ publicKey, signal })
  if (!credential?.response.userHandle) throw new DOMException('', 'NotAllowedError')
  return {
    ...common(credential),
    response: {
      clientDataJSON: encode(credential.response.clientDataJSON),
      authenticatorData: encode(credential.response.authenticatorData),
      signature: encode(credential.response.signature),
      userHandle: encode(credential.response.userHandle),
    },
  }
}

export function passkeyError(error, fallback) {
  if (error?.name === 'NotAllowedError') return fallback
  if (error?.name === 'InvalidStateError') return '这个通行密钥可能已添加，请查看列表或选择其他设备'
  if (error?.name === 'SecurityError' || error?.name === 'NotSupportedError') {
    return '当前浏览器无法使用通行密钥，请试试 Safari 或系统浏览器'
  }
  return ''
}
