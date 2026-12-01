import { CODE_BASE } from './codeLibrary'

// These assets belong to reviewed v1 releases. A later version can use its
// normal code page without implying that this bundled demo runs its source.
const projects = new Map(Object.entries({
  'aurora-flow': { cover: '0a222734-33db-543a-b14b-e322ab81b1d9' },
  'harmonic-studio': { cover: '060c142b-3275-5e8f-b670-b4526271e1aa' },
  'pocket-pixel': { cover: '2162cd5e-22a6-5455-af8f-355fd486b283', play: '/play/pocket-pixel-v1/index.html' },
  'pathfinding-lab': { cover: '0592e185-d37e-545f-97e3-5e385a4cdfaf', play: '/play/pathfinding-lab-v1/index.html' },
  'c-maze-forge': { cover: '0dae6714-68b5-5cfd-b9e3-f8847f3de7e7' },
  'python-generative-posters': { cover: 'd0e1fe82-fddf-53b0-b9d3-ee7f0336532f' },
}))

export function codeProjectFeatures(slug, version) {
  const assets = version === 1 ? projects.get(slug) : undefined
  return assets ? {
    cover: `${CODE_BASE}/entries/${slug}/images/${assets.cover}?v=${version}`,
    play: assets.play || '',
  } : {}
}
