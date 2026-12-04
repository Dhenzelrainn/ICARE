import { execFileSync } from 'node:child_process'
import path from 'node:path'
import process from 'node:process'
import { setTimeout as sleep } from 'node:timers/promises'

const normalize = (text) => text.replaceAll('\\', '/').toLowerCase()

// True only for this project's own Vite or Flask server.
export function isOwnServer(commandLine, projectRoot) {
  const command = normalize(commandLine ?? '')
  const root = normalize(path.join(projectRoot, '/'))

  return (
    (command.includes(`${root}frontend/node_modules/`) && command.includes('vite.js'))
    || (command.includes(`${root}.venv/`) && command.includes('-m flask run'))
  )
}

export function findListeners(ports) {
  const script = `Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in ${ports.join(',')} } |
    ForEach-Object {
      $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)"
      "$($_.LocalPort)\`t$($_.OwningProcess)\`t$($p.CommandLine)"
    }
    exit 0`
  const output = execFileSync(
    'powershell.exe',
    ['-NoProfile', '-NonInteractive', '-Command', script],
    { encoding: 'utf8' },
  )

  return output.split(/\r?\n/).filter(Boolean).map((line) => {
    const [port, pid, commandLine] = line.split('\t')
    return { port: Number(port), pid: Number(pid), commandLine }
  })
}

// Stops leftover servers from this project. Returns false if a port stays taken.
// shortcut: Windows only; add an lsof lookup if someone develops on macOS or Linux.
export async function freePorts(ports, projectRoot) {
  if (process.platform !== 'win32') return true

  const listeners = findListeners(ports)
  const foreign = listeners.filter((item) => !isOwnServer(item.commandLine, projectRoot))

  if (foreign.length > 0) {
    for (const { port, pid } of foreign) {
      console.error(`Port ${port} is used by another program (PID ${pid}). Stop it, then retry.`)
    }
    return false
  }

  for (const { port, pid } of listeners) {
    console.log(`Stopping leftover server on port ${port} (PID ${pid}).`)
    try {
      process.kill(pid)
    } catch (error) {
      if (error.code !== 'ESRCH') {
        console.error(`Could not stop PID ${pid}: ${error.message}`)
        return false
      }
    }
  }

  if (listeners.length > 0) await sleep(1000)
  return true
}
