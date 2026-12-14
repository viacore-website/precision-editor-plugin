import { expect, mock, test } from 'claude-code/testing'

import { pageName, selectionLine, sourceOf, stepFor } from '../hooks/register'

const GITDIR = '/work/precision-website/.git'
const CHANNEL = GITDIR + '/precision-preview'

/** The kit hands paths over resolved for this computer (D:\work\...): compare them as /work/... */
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

/** The machine beneath the plugin: git, a file system in memory, and the prompt box. */
function machine(on: any, files: Record<string, string>, gitOut: Record<string, string> = {}) {
  const box = { draft: '', submitted: [] as { text: string; context?: readonly string[] }[] }
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: '/work/precision-website' }))
  on('process.run', (_: unknown, e: any) => {
    const [cmd, ...args] = e.argv
    if (cmd === 'xcode-select') return { deny: 'not a Mac' }
    const out: Record<string, string> = {
      'remote get-url origin': 'https://github.com/viacore-website/precision-landscaping-new.git',
      'rev-parse --show-toplevel': '/work/precision-website',
      'rev-parse --absolute-git-dir': GITDIR,
      'branch --show-current': 'showdomain',
      'rev-parse HEAD': 'abc123',
      'status --porcelain --untracked-files=all': '',
      ...gitOut,
    }
    const text = out[args.join(' ')]
    return { value: { exitCode: text === undefined ? 1 : 0, stdout: text ?? '', stderr: '' } }
  })
  on('fs.read', (_: unknown, e: any) => {
    if (e.path.endsWith('config.json')) return { value: '{"approver":"Kyle"}' }
    if (!(norm(e.path) in files)) return { deny: 'missing' }
    return { value: files[norm(e.path)] }
  })
  on('fs.write', (_: unknown, e: any) => {
    files[norm(e.path)] = e.text
    return { value: undefined }
  })
  on('prompt.read', () => ({ value: { text: box.draft, cursor: box.draft.length } }))
  on('prompt.fill', (_: unknown, e: any) => {
    box.draft = e.mode === 'append' ? box.draft + e.text : e.text
    return { isFilled: true }
  })
  on('prompt.submit', (_: unknown, e: any) => {
    box.submitted.push({ text: e.text, context: e.context })
    return { text: e.text }
  })
  return box
}

test('page names and sources in plain words', () => {
  expect(pageName('/')).toBe('home page')
  expect(pageName('/deck-installation/vaughan.html')).toBe('deck installation: vaughan page')
  expect(pageName('/blog/pool-cost-ontario')).toBe('"pool cost ontario" blog post')
  expect(sourceOf('/blog/pool-cost-ontario')).toMatch(/php\/blogdata\.php.*title=pool-cost-ontario/)
  expect(sourceOf('/contact.html')).toBe('contact.html')
})

test('session start connects the preview: secret and state written', async ($, on) => {
  mock.clock(on)
  const files: Record<string, string> = { [GITDIR + '/precision-notes/current.json']: '{"id":"sam-decks-intro-1214","title":"Decks intro"}' }
  machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  expect(files[CHANNEL + '/secret']).toMatch(/^[0-9a-f]{32}$/)
  const state = JSON.parse(files[CHANNEL + '/state.json'] ?? '{}')
  expect(state.change).toBe('Decks intro')
  expect(state.busy).toBe(false)
})

test('a click on the page fills the prompt box, and its details go along when sent', async ($, on) => {
  const clock = mock.clock(on)
  const files: Record<string, string> = {}
  const box = machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })

  const request = {
    id: '1700000000.000001', kind: 'select', page: '/decks-fences-maintenance.html', element: 'heading',
    text: 'Custom decks built to last', image: '', where: 'section:nth-of-type(2) > h2:nth-of-type(1)', shared: false,
  }
  files[CHANNEL + '/request.json'] = JSON.stringify(request)
  await clock.advance(1100)
  expect(box.draft).toBe(selectionLine(request as any))
  expect(box.draft).toMatch(/^Change this heading "Custom decks built to last" on the decks fences maintenance page: $/)
  expect(box.submitted).toHaveLength(0)    // never sent by itself

  await $.prompt.submit({ text: box.draft + 'make it say Decks built for Ontario winters' } as any)
  const sent = box.submitted[0]
  expect(sent?.context?.join('\n')).toMatch(/source: decks-fences-maintenance\.html/)

  // the same request is not handled twice
  await clock.advance(1100)
  expect(box.submitted).toHaveLength(1)
})

test('Send to Kyle asks Claude in plain words', async ($, on) => {
  const clock = mock.clock(on)
  const files: Record<string, string> = {}
  const box = machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  files[CHANNEL + '/request.json'] = JSON.stringify({ id: '1700000001.0', kind: 'send', page: '/' })
  await clock.advance(1100)
  expect(box.submitted[0]?.text).toMatch(/send to Kyle/)
})

test('a request left from an earlier session is not run again', async ($, on) => {
  const clock = mock.clock(on)
  const files: Record<string, string> = {
    [CHANNEL + '/request.json']: JSON.stringify({ id: '1600000000.0', kind: 'send', page: '/' }),
  }
  const box = machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  await clock.advance(3000)
  expect(box.submitted).toHaveLength(0)
})

test('Undo asks Claude in plain words (Claude still checks first)', async ($, on) => {
  const clock = mock.clock(on)
  const files: Record<string, string> = {}
  const box = machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  files[CHANNEL + '/request.json'] = JSON.stringify({ id: '1700000002.0', kind: 'undo', page: '/' })
  await clock.advance(1100)
  expect(box.submitted[0]?.text).toMatch(/put back my last edit/)
})

test('two picks in one message both send their page details', async ($, on) => {
  const clock = mock.clock(on)
  const files: Record<string, string> = {}
  const box = machine(on, files)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  const a = { id: '1700000003.0', kind: 'select', page: '/decks.html', element: 'heading', text: 'Decks', image: '', where: 'h1', shared: false }
  const b = { id: '1700000004.0', kind: 'select', page: '/pergolas.html', element: 'photo', text: '', image: '/img/p.webp', where: 'img', shared: false }
  files[CHANNEL + '/request.json'] = JSON.stringify(a)
  await clock.advance(1100)
  files[CHANNEL + '/request.json'] = JSON.stringify(b)
  await clock.advance(1100)
  await $.prompt.submit({ text: box.draft + 'swap these' } as any)
  const context = box.submitted[0]?.context?.join('\n') ?? ''
  expect(context).toMatch(/decks\.html/)
  expect(context).toMatch(/pergolas\.html/)
})

test('the page refreshes only when website files changed', async ($, on) => {
  mock.clock(on)
  const files: Record<string, string> = {}
  const gitOut: Record<string, string> = {}
  machine(on, files, gitOut)
  await $.session.start({ cwd: '/work/precision-website', surface: 'desktop', isInteractive: true })
  const token = () => JSON.parse(files[CHANNEL + '/state.json'] ?? '{}').token
  const first = token()
  await $.tool.call({ tool: 'Read', file_path: '/work/precision-website/index.html' } as any).catch(() => undefined)
  expect(token()).toBe(first)
  gitOut['status --porcelain --untracked-files=all'] = ' M index.html'
  await $.tool.call({ tool: 'Edit', file_path: '/work/precision-website/index.html', old_string: 'a', new_string: 'b' } as any).catch(() => undefined)
  expect(token()).not.toBe(first)
})

test('the bar says what Claude is doing in plain words', () => {
  expect(stepFor('Edit', {})).toBe('Making the change…')
  expect(stepFor('Bash', { command: 'site show' })).toBe('Sending to the preview site…')
  expect(stepFor('Bash', { command: 'site save "new heading"' })).toBe('Saving…')
  expect(stepFor('Bash', { command: 'site golive' })).toBe('Looking at what can go live…')
  expect(stepFor('Bash', { command: 'site golive --pick 1 --note "x"' })).toBe('Sending it to Kyle…')
  expect(stepFor('Bash', { command: 'ls' })).toBe('Claude is working…')
})
