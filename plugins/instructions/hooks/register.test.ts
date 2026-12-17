import type { InstructionFile, On } from 'claude-code'
import { expect, test } from 'claude-code/testing'

// The instruction files a real session handed to prompt.context (Claude Code 2.1.296, macOS),
// in the same order and kinds. The home directory and project paths are replaced; contents are cut short.
const HOME = '/tmp/home'
const REAL: InstructionFile[] = [
  { path: `${HOME}/.claude/CLAUDE.md`, kind: 'user', content: '# Global rules' },
  { path: `${HOME}/.claude/rules/local-env.md`, kind: 'user', content: '# Local environment' },
  { path: `${HOME}/.claude/rules/asset-generation.md`, kind: 'user', content: '# Asset generation' },
  { path: `${HOME}/dev/app/CLAUDE.md`, kind: 'project', content: '# app' },
  { path: `${HOME}/.claude/projects/-tmp-home-dev-app/memory/MEMORY.md`, kind: 'memory', content: '- [note](note.md)' },
]
const BLOCKS = [
  { name: 'claudeMd', text: '...' },
  { name: 'currentDate', text: "Today's date is 2026-10-12." },
]
// One distinct stub per bundled file, in the order the mod adds them
const TEXTS = [
  ['/instructions/communication.md', '# Communication\n'],
  ['/instructions/living-artifacts.md', '# Living artifacts\n'],
] as const

// The engine beneath: answers the files as handed, and serves the bundled files from fs.read.
// The test's $ has no plugin root, so the paths the mod reads are recorded and compared instead.
const textFor = (path: string) => TEXTS.find(([suffix]) => path.endsWith(suffix))?.[1]
const world = (on: On) => {
  const read: string[] = []
  on('fs.read', (_$, e) => {
    const text = textFor(e.path)
    if (text === undefined) return { deny: 'ENOENT' }
    read.push(e.path)
    return { value: text }
  })
  on('prompt.context', (_$, e) => ({ blocks: e.blocks, instructionFiles: e.instructionFiles }))
  return read
}
const ours = (paths: readonly string[]): InstructionFile[] =>
  paths.map(path => ({ path, kind: 'user', content: textFor(path) ?? '' }))

test('adds the bundled files as user files after the last user file', async ($, on) => {
  const read = world(on)
  const r = await $.prompt.context({ blocks: BLOCKS, instructionFiles: REAL })
  expect(read).toHaveLength(TEXTS.length)
  TEXTS.forEach(([suffix], i) => {
    expect(read[i]?.startsWith('/')).toBe(true)
    expect(read[i]?.endsWith(suffix)).toBe(true)
  })
  expect(r.instructionFiles).toEqual([...REAL.slice(0, 3), ...ours(read), ...REAL.slice(3)])
  // the engine renders the claudeMd block again from the files, framing ours as it frames ~/.claude/CLAUDE.md
  const claudeMd = r.blocks.find(b => b.name === 'claudeMd')?.text
  TEXTS.forEach(([, text], i) => {
    expect(claudeMd).toContain(`Contents of ${read[i]} (user's private global instructions for all projects):\n\n${text}`)
  })
})

test('goes first when there is no managed or user file', async ($, on) => {
  const read = world(on)
  const r = await $.prompt.context({ blocks: BLOCKS, instructionFiles: REAL.slice(3) })
  expect(r.instructionFiles).toEqual([...ours(read), ...REAL.slice(3)])
})

test('adds nothing when a hook rewrote the claudeMd text', async ($, on) => {
  world(on)
  const r = await $.prompt.context({ blocks: BLOCKS })
  expect(r.instructionFiles).toBeUndefined()
  expect(r.blocks).toEqual(BLOCKS)
})

test('does not add a file twice', async ($, on) => {
  // a first run learns the paths the mod uses, a second run hands those files back already loaded
  const read = world(on)
  await $.prompt.context({ blocks: BLOCKS, instructionFiles: REAL })
  const loaded = [...REAL, ...ours(read)]
  const r = await $.prompt.context({ blocks: BLOCKS, instructionFiles: loaded })
  expect(r.instructionFiles).toEqual(loaded)
})
