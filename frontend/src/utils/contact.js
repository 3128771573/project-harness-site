// Defensive rendering in addition to backend validation; never accept an arbitrary scheme.
export function githubProfile(value) {
  if (typeof value !== 'string') return ''
  const match = /^https:\/\/github\.com\/([a-z\d](?:[a-z\d-]{0,37}[a-z\d])?)\/?$/i.exec(value.trim())
  return match && !match[1].includes('--') ? `https://github.com/${match[1]}` : ''
}

export function publicEmail(value) {
  if (typeof value !== 'string') return ''
  const email = value.trim()
  return email.length <= 254 && /^[^\s@<>"?&:;,\\]+@[^\s@<>"?&:;,\\]+\.[^\s@<>"?&:;,\\]+$/.test(email) ? email : ''
}

export function emailHref(value) {
  const email = publicEmail(value)
  return email ? `mailto:${encodeURIComponent(email).replace('%40', '@')}` : ''
}
