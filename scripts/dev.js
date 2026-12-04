import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { freePorts } from './ports.js'

const projectRoot = fileURLToPath(new URL('..', import.meta.url))
const isWindows = process.platform === 'win32'
const pythonPath = path.join(
  projectRoot,
  '.venv',
  isWindows ? 'Scripts' : 'bin',
  isWindows ? 'python.exe' : 'python',
)
const vitePath = path.join(
  projectRoot,
  'frontend',
  'node_modules',
  'vite',
  'bin',
  'vite.js',
)

for (const [name, filePath] of [
  ['project Python environment', pythonPath],
  ['Vite installation', vitePath],
]) {
  if (!existsSync(filePath)) {
    console.error(`Missing ${name}: ${filePath}`)
    process.exit(1)
  }
}

if (!(await freePorts([5000, 5173], projectRoot))) process.exit(1)

const children = []
let shuttingDown = false
let exitCode = 0

console.log('Starting Flask at http://127.0.0.1:5000')
console.log('Starting Vite at http://127.0.0.1:5173')
console.log('Press Ctrl+C to stop both servers.')

function stopServers(code = 0) {
  if (shuttingDown) return

  shuttingDown = true
  exitCode = code

  for (const child of children) {
    if (child.exitCode === null && child.signalCode === null) {
      child.kill()
    }
  }
}

function startServer(name, executable, args, cwd) {
  const child = spawn(executable, args, {
    cwd,
    env: process.env,
    stdio: 'inherit',
  })

  children.push(child)

  child.on('error', (error) => {
    console.error(`${name} could not start: ${error.message}`)
    stopServers(1)
  })

  child.on('close', (code, signal) => {
    if (!shuttingDown) {
      if (code !== 0) {
        console.error(`${name} stopped with exit code ${code ?? signal}.`)
      }
      stopServers(code ?? 1)
    }

    if (
      shuttingDown
      && children.every(
        (server) => server.exitCode !== null || server.signalCode !== null,
      )
    ) {
      process.exitCode = exitCode
    }
  })
}

process.on('SIGINT', () => stopServers())
process.on('SIGTERM', () => stopServers())
if (isWindows) {
  process.on('SIGBREAK', () => stopServers())
}

startServer(
  'Flask',
  pythonPath,
  ['-m', 'flask', 'run', '--host', '127.0.0.1', '--port', '5000', '--no-reload'],
  projectRoot,
)
startServer(
  'Vite',
  process.execPath,
  [
    vitePath,
    '--host',
    '127.0.0.1',
    '--port',
    '5173',
    '--strictPort',
    '--force',
  ],
  path.join(projectRoot, 'frontend'),
)
