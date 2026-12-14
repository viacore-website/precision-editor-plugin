// The Claude side of the live preview (preview/router.php + preview/toolbar.js).
//
// The preview server and this module talk through files in <git dir>/precision-preview/:
//   secret        written here at session start; only pages the preview server made carry it
//   state.json    written here: { token, busy, step, change, approver } - the bar refreshes the
//                 page whenever `token` changes (only when the website files really changed) and
//                 shows what Claude is doing (`step`) while `busy`
//   request.json  written by the preview server when the person uses the bar; read here
// A click on "Select" puts one plain line in the prompt box (never sent by itself); the page
// details go along as hidden context when the person sends that message. "Undo" and "Send to
// Kyle" ask Claude, in plain words, to run those steps (both still check with the person).

import type { EngineInterface, Register } from 'claude-code'

type Config = { repo: string; approver: string }
type Request = {
  id: string; kind: 'select' | 'send' | 'undo' | 'preview'; page: string; element: string; text: string
  image: string; where: string; shared: boolean; menu?: boolean
}
type Channel = { site: string; dir: string; cfg: Config }

const ASK_SEND = 'I think my changes are ready to go live. Which ones can go? Please get them ready to send to Kyle.'
const ASK_UNDO = 'Please put back my last edit.'
const ASK_PREVIEW = 'Please send my changes to the preview site.'

/** "/deck-installation/vaughan.html" -> "deck installation: vaughan page" */
export function pageName(page: string): string {
  const path = page.replace(/^\/+/, '') || 'index.html'
  const blog = path.match(/^(?:pools\/)?blog\/([^/?#]+)/)
  if (blog?.[1]) return `"${blog[1].replace(/-/g, ' ')}" blog post`
  if (path === 'index.html') return 'home page'
  const words = (s: string) => s.replace(/[-_]+/g, ' ')
  const parts = path.replace(/\.html$/, '').split('/')
  const last = words(parts.pop() ?? path)
  return parts.length ? `${words(parts.join(' '))}: ${last} page` : `${last} page`
}

/** Where the selected thing is written in the website folder. */
export function sourceOf(page: string): string {
  const path = page.replace(/^\/+/, '')
  const blog = path.match(/^(pools\/)?blog\/([^/?#]+)/)
  if (blog) return `${blog[1] ?? ''}php/blogdata.php, the post whose url is blog-article.php?title=${blog[2]}`
  if (path === '' || path.endsWith('/')) return `${path}index.html`
  return path
}

/** The one line put in the prompt box for a selection. */
export function selectionLine(r: Request): string {
  const what = r.text ? `${r.element} "${r.text.length > 60 ? r.text.slice(0, 57) + '…' : r.text}"` : r.element
  const shared = r.menu ? ' (it is in the menu, on every page)' : r.shared ? ' (it is in the footer)' : ''
  return `Change this ${what} on the ${pageName(r.page)}${shared}: `
}

export function selectionContext(r: Request): string {
  return [
    'The person selected this on the live preview with the Select tool:',
    `- page: ${r.page} (source: ${sourceOf(r.page)})`,
    `- element: ${r.element}${r.text ? `, text: "${r.text}"` : ''}`,
    r.image ? `- image file: ${r.image}` : '',
    `- position on the page (CSS path): ${r.where}`,
    r.menu ? '- it is in the menu, which is the same on every page: change it in nav/nav.html, then run site menu to copy it onto every page'
      : r.shared ? '- it is inside the footer, which only Kyle changes' : '',
  ].filter(Boolean).join('\n')
}

let channel: Channel | null = null
let busy = false
let step = ''
let token = 0
let stamp = ''
let lastFiles: string | null = null
let lastRequest = ''
let pending: { line: string; context: string }[] = []

async function git($: EngineInterface, cwd: string, ...args: string[]) {
  try {
    const r = await $.process.run(['git', ...args], { cwd, timeoutMs: 15000 })
    return r.exitCode === 0 ? r.stdout.trim() : null
  } catch {
    return null
  }
}

/** The website folder this session runs in, and its preview channel; null anywhere else. */
async function findChannel($: EngineInterface): Promise<Channel | null> {
  let cfg: Config = { repo: 'viacore-website/precision-landscaping-new', approver: 'Kyle' }
  try {
    cfg = { ...cfg, ...JSON.parse((await $.fs.read(`${$.plugin.root}/config.json`)) as string) }
  } catch {
    // keep the defaults
  }
  // On a Mac, git before Apple's developer tools are installed pops up an installer window.
  try {
    const tools = await $.process.run(['xcode-select', '-p'], { timeoutMs: 5000 })
    if (tools.exitCode !== 0) return null
  } catch {
    // not a Mac
  }
  const cwd = await $.session.cwd()
  const origin = (await git($, cwd, 'remote', 'get-url', 'origin')) ?? ''
  if (!origin.toLowerCase().replace(/\.git$/, '').includes(cfg.repo.toLowerCase())) return null
  const site = await git($, cwd, 'rev-parse', '--show-toplevel')
  const gitDir = await git($, cwd, 'rev-parse', '--absolute-git-dir')
  if (!site || !gitDir) return null
  return { site, dir: `${gitDir.replace(/\\/g, '/')}/precision-preview`, cfg }
}

function randomSecret(): string {
  const bytes = new Uint8Array(16)
  try {
    crypto.getRandomValues(bytes)
  } catch {
    for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256)
  }
  return Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')
}

async function writeState($: EngineInterface) {
  if (!channel) return
  // The open change is a label `site start` keeps in <git dir>/precision-notes/current.json.
  let change = ''
  try {
    const notes = channel.dir.replace(/precision-preview$/, 'precision-notes')
    change = String(JSON.parse((await $.fs.read(`${notes}/current.json`)) as string).title ?? '')
  } catch {
    // no change named yet
  }
  await $.fs.write(`${channel.dir}/state.json`, JSON.stringify({
    token: `${stamp}-${token}`, busy, step: busy ? step : '', change, approver: channel.cfg.approver,
  }))
}

/** Refresh the page only when the website files (or the open change) really changed. */
async function changed($: EngineInterface) {
  if (!channel) return
  const files = [
    await git($, channel.site, 'rev-parse', 'HEAD'),
    await git($, channel.site, 'status', '--porcelain', '--untracked-files=all'),
  ].join('\n')
  if (lastFiles !== null && files !== lastFiles) token++
  lastFiles = files
  await writeState($)
}

/** What the bar says while Claude works, in plain words. */
export function stepFor(tool: string, input: unknown): string {
  const cmd = String((input as { command?: unknown } | null)?.command ?? '')
  if (tool === 'Edit' || tool === 'Write' || tool === 'MultiEdit') return 'Making the change…'
  if (/\bsite\s+(show|send-preview)\b/.test(cmd)) return 'Sending to the preview site…'
  if (/\bsite\s+go-?live\b.*--(pick|all)/.test(cmd)) return 'Sending it to Kyle…'
  if (/\bsite\s+go-?live\b/.test(cmd)) return 'Looking at what can go live…'
  if (/\bsite\s+save\b/.test(cmd)) return 'Saving…'
  if (/\bsite\s+(undo|cancel)/.test(cmd)) return 'Putting things back…'
  if (/\bsite\s+photo\b/.test(cmd)) return 'Preparing the photo…'
  if (/\bsite\s+start\b/.test(cmd)) return 'Getting ready…'
  if (tool === 'Read' || tool === 'Grep' || tool === 'Glob' || /\bsite\s+find\b/.test(cmd)) return 'Looking at the page…'
  return 'Claude is working…'
}

async function handle($: EngineInterface, r: Request) {
  if (r.kind === 'send' || r.kind === 'undo' || r.kind === 'preview') {
    await $.prompt.submit({ text: r.kind === 'send' ? ASK_SEND : r.kind === 'preview' ? ASK_PREVIEW : ASK_UNDO })
    return
  }
  if (r.kind === 'select') {
    const line = selectionLine(r)
    pending = [...pending.filter(p => p.line !== line), { line, context: selectionContext(r) }].slice(-5)
    const { text } = await $.prompt.read()
    await $.prompt.fill(text.trim() === '' ? { text: line } : { text: `\n${line}`, mode: 'append' })
  }
}

async function poll($: EngineInterface) {
  if (!channel) return
  let raw: string
  try {
    raw = (await $.fs.read(`${channel.dir}/request.json`)) as string
  } catch {
    return   // nothing asked yet
  }
  let r: Request
  try {
    r = JSON.parse(raw)
  } catch {
    return
  }
  if (!r.id || r.id <= lastRequest) return
  lastRequest = r.id
  await handle($, r)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    busy = false
    channel = await findChannel($)
    if (channel) {
      // A request left from an earlier session must not run again now.
      try {
        lastRequest = JSON.parse((await $.fs.read(`${channel.dir}/request.json`)) as string).id ?? ''
      } catch {
        lastRequest = ''
      }
      await $.fs.write(`${channel.dir}/secret`, randomSecret())
      stamp = randomSecret().slice(0, 8)
      lastFiles = null
      await changed($)
      $.clock.every(1000, () => poll($))
    }
    return started
  })

  on('turn.start', async ($, e, next) => {
    busy = true
    step = 'Claude is working…'
    await writeState($)
    return next(e)
  })

  // Claude finished replying (or was stopped): the page shows the result and "Live" again.
  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    busy = false
    await changed($)
    return result
  })

  // Each edit Claude makes refreshes the preview straight away, mid-reply too.
  on('tool.call', async ($, e, next) => {
    if (channel) {
      const now = stepFor(String(e.tool), e)
      if (now !== step) {
        step = now
        await writeState($)
      }
    }
    try {
      return await next(e)
    } finally {
      // even a step that stopped half-way may have changed files: the page shows what is there now
      if (channel && ['Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Bash'].includes(String(e.tool))) {
        await changed($)
      }
    }
  })

  // The page details of a selection go along with the message, out of sight.
  on('prompt.submit', async ($, e, next) => {
    const mine = pending.filter(p => e.text.includes(p.line.trim()))
    if (mine.length) {
      pending = []
      return next({ ...e, context: [...(e.context ?? []), ...mine.map(p => p.context)] })
    }
    return next(e)
  })
}
