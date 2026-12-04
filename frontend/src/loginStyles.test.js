import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const loginStyles = await readFile(
  new URL('../../static/css/login.css', import.meta.url),
  'utf8',
)

function relativeLuminance(rgb) {
  const [red, green, blue] = rgb.map((value) => {
    const channel = value / 255
    return channel <= 0.04045
      ? channel / 12.92
      : ((channel + 0.055) / 1.055) ** 2.4
  })

  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function contrastRatio(first, second) {
  const [lighter, darker] = [
    relativeLuminance(first),
    relativeLuminance(second),
  ].sort((a, b) => b - a)

  return (lighter + 0.05) / (darker + 0.05)
}

test('brand text keeps normal-text contrast over the brightest mesh color', () => {
  const scrim = loginStyles.match(
    /--login-mesh-scrim:\s*rgb\((\d+)\s+(\d+)\s+(\d+)\s*\/\s*(\d+(?:\.\d+)?)%\);/,
  )
  assert.ok(scrim, 'the login mesh needs a dark contrast scrim')

  const backgroundImage = loginStyles.match(
    /background-image:\s*([\s\S]*?);/,
  )?.[1]
  assert.match(
    backgroundImage,
    /^\s*linear-gradient\(var\(--login-mesh-scrim\),\s*var\(--login-mesh-scrim\)\),/,
  )

  const blendModes = loginStyles.match(
    /background-blend-mode:\s*([^;]+);/,
  )?.[1]
  assert.match(blendModes, /^\s*normal\s*,/)

  for (const selector of ['.brand-eyebrow', '.brand-heading', '.brand-copy']) {
    const declaration = loginStyles.match(
      new RegExp(`${selector.replace('.', '\\.')}\\s*\\{([^}]+)\\}`),
    )?.[1]
    assert.match(declaration, /color:\s*#fff;/i)
  }

  const scrimRgb = scrim.slice(1, 4).map(Number)
  const opacity = Number(scrim[4]) / 100
  const brightestComposite = scrimRgb.map(
    (channel) => channel * opacity + 255 * (1 - opacity),
  )

  assert.ok(
    contrastRatio([255, 255, 255], brightestComposite) >= 4.5,
    'white brand text must meet WCAG AA against the brightest possible mesh',
  )
})
