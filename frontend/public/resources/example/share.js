const shareUrl = new URL(location.pathname, location.origin).href
const copyButton = document.querySelector('#copy-share')
const shareNotice = document.querySelector('#share-notice')

copyButton.hidden = false
copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(shareUrl)
    shareNotice.textContent = '分享链接已复制。'
  } catch {
    shareNotice.textContent = shareUrl
  }
  shareNotice.hidden = false
})

const pageUrl = new URL(location.href)
const requestedFile = pageUrl.searchParams.get('download')
const entry = [...document.querySelectorAll('[data-file]')].find(row => row.dataset.file === requestedFile)
if (entry) {
  // The download short link counts the request before returning to this page.
  const fileLink = entry.querySelector('.original')
  const downloadButton = entry.querySelector('.download')
  downloadButton.href = fileLink.href
  downloadButton.download = fileLink.download
  downloadButton.textContent = '再次下载'
  downloadButton.setAttribute('aria-label', `再次下载 ${fileLink.download}`)
  document.querySelector('#download-notice').hidden = false
  pageUrl.searchParams.delete('download')
  history.replaceState(null, '', pageUrl)
  fileLink.click()
}
