export function useAvatarFallback(event) {
  const image = event.currentTarget
  const fallback = '/avatar-placeholder.png'
  if (image.getAttribute('src') !== fallback) image.src = fallback
}
