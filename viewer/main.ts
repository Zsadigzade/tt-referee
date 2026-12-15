import { rallyAt, scoreAt, seconds, type Match, type Rally } from './timing'

const video = document.querySelector('video')!
const rows = document.querySelector('tbody')!
const timeline = document.querySelector('nav')!
const notice = document.querySelector('#notice')!
const prev = document.querySelector<HTMLButtonElement>('#prev')!
const next = document.querySelector<HTMLButtonElement>('#next')!
const toggle = document.querySelector<HTMLButtonElement>('#toggle')!
const json = document.querySelector<HTMLInputElement>('#json')!
const file = document.querySelector<HTMLInputElement>('#video')!
let match: Match = { fps: 120, rallies: [] }
let url = ''
let active = -1

function start(r: Rally) {
  return seconds(r.start, match.fps)
}

function neighbor(direction: number) {
  const index = rallyAt(match, video.currentTime)
  if (index >= 0) return match.rallies[index + direction]
  return direction > 0
    ? match.rallies.find(r => start(r) > video.currentTime)
    : match.rallies.findLast(r => start(r) < video.currentTime)
}

function seek(r?: Rally) {
  if (r && video.readyState) video.currentTime = start(r)
}

function sync() {
  const score = scoreAt(match, video.currentTime)
  document.querySelector('#points')!.textContent = score.left + ' – ' + score.right
  document.querySelector('#games')!.textContent = 'Games ' + score.games_left + ' – ' + score.games_right
  const index = rallyAt(match, video.currentTime)
  if (index !== active) {
    for (const container of [timeline, rows]) {
      container.children[active]?.removeAttribute('aria-current')
      container.children[index]?.setAttribute('aria-current', 'true')
    }
    active = index
  }
  prev.disabled = !video.readyState || !neighbor(-1)
  next.disabled = !video.readyState || !neighbor(1)
  toggle.disabled = !video.readyState
  toggle.textContent = video.paused ? 'Play (Space)' : 'Pause (Space)'
}

function render() {
  rows.replaceChildren()
  timeline.replaceChildren()
  active = -1
  match.rallies.forEach((r, i) => {
    const winner = r.predicted ?? 'unknown'
    const mark = r.correct === false ? ' ×' : ''
    const block = document.createElement('button')
    block.className = winner
    block.textContent = String(i + 1) + mark
    block.setAttribute('aria-label', 'Rally ' + (i + 1) + ', ' + winner + (mark ? ', incorrect' : ''))
    block.style.flexGrow = String(r.end - r.start + 1)
    block.disabled = !video.readyState
    block.onclick = () => seek(r)
    timeline.append(block)
    const row = rows.insertRow()
    const jump = document.createElement('button')
    jump.textContent = 'Rally ' + (i + 1)
    jump.disabled = block.disabled
    jump.onclick = () => seek(r)
    row.insertCell().append(jump)
    for (const value of [start(r).toFixed(2), r.server ?? '—', winner + mark,
      r.truth ?? '—', r.score.left + ' – ' + r.score.right]) {
      row.insertCell().textContent = value
    }
  })
  sync()
}

json.onchange = async () => {
  const input = json.files?.[0]
  if (!input) return
  try {
    const data: Match = JSON.parse(await input.text())
    if (input !== json.files?.[0]) return
    if (!Number.isFinite(data.fps) || data.fps <= 0 || !Array.isArray(data.rallies)
      || data.rallies.some(r => !r.score || !Number.isInteger(r.start)
        || !Number.isInteger(r.end) || r.start < 0 || r.end < r.start)) throw Error()
    match = data
    notice.textContent = match.message ?? (match.rallies.length + ' rallies · ' + match.fps + ' fps')
  } catch {
    match = { fps: 120, rallies: [] }
    notice.textContent = 'Cannot read this match. Choose a TT Referee JSON file.'
  }
  render()
}

file.onchange = () => {
  const input = file.files?.[0]
  if (!input) return
  if (url) URL.revokeObjectURL(url)
  url = URL.createObjectURL(input)
  video.src = url
}
video.onloadedmetadata = video.onemptied = render
video.onerror = () => { notice.textContent = 'This video could not be played in your browser.' }
video.ontimeupdate = video.onseeked = video.onplay = video.onpause = sync
prev.onclick = () => seek(neighbor(-1))
next.onclick = () => seek(neighbor(1))
toggle.onclick = () => {
  if (video.paused) void video.play()
  else video.pause()
}
document.addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey || !video.readyState) return
  const key = event.key.toLowerCase()
  if (key === 'n') next.click()
  else if (key === 'p') prev.click()
  else if (key === ' ' && !(event.target as Element).closest('button,input,video')) {
    event.preventDefault()
    if (!event.repeat) toggle.click()
  }
})
