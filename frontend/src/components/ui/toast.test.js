import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const toastSource = await readFile(new URL('./toast.jsx', import.meta.url), 'utf8')
const getComponentClasses = (componentName) => toastSource.match(
  new RegExp(`function ${componentName}\\([\\s\\S]*?className=\\{cn\\(\\s*"([^"]+)"`),
)?.[1]
const viewportClasses = getComponentClasses('ToastViewport')
const toastClasses = getComponentClasses('Toast')
const contentClasses = getComponentClasses('ToastContent')
const titleClasses = getComponentClasses('ToastTitle')
const descriptionClasses = getComponentClasses('ToastDescription')

test('toast viewport stays 24px from the bottom-right and adapts to narrow screens', () => {
  assert.ok(viewportClasses, 'toast viewport classes should be present')
  assert.match(viewportClasses, /bottom-6/)
  assert.match(viewportClasses, /right-6/)
  assert.match(viewportClasses, /left-auto/)
  assert.match(viewportClasses, /w-\[calc\(100vw_-_3rem\)\]/)
  assert.match(viewportClasses, /max-w-\[356px\]/)
  assert.doesNotMatch(viewportClasses, /inset-x-4|mx-auto/)
  assert.doesNotMatch(viewportClasses, /(?:^|\s)w-auto(?:\s|$)/)
  assert.doesNotMatch(viewportClasses, /(?:^|\s)sm:w-full(?:\s|$)/)
})

test('toast surface uses compact ICARE radius, padding, and elevation', () => {
  assert.ok(toastClasses, 'toast surface classes should be present')
  assert.match(toastClasses, /rounded-lg/)
  assert.match(toastClasses, /shadow-\[var\(--shadow-sm\)\]/)
  assert.match(toastClasses, /font-sans/)
  assert.doesNotMatch(toastClasses, /rounded-2xl|shadow-lg|(?:^|\s)shadow-sm(?:\s|$)/)

  assert.ok(contentClasses, 'toast content classes should be present')
  assert.match(contentClasses, /px-\[var\(--space-4\)\]/)
  assert.match(contentClasses, /py-\[var\(--space-3\)\]/)
  assert.match(contentClasses, /gap-\[var\(--space-2\)\]/)
  assert.doesNotMatch(contentClasses, /overflow-hidden/)
})

test('toast messages use 14px medium Inter and wrap when needed', () => {
  assert.ok(titleClasses, 'toast title classes should be present')
  assert.match(titleClasses, /text-sm/)
  assert.match(titleClasses, /font-medium/)

  assert.ok(descriptionClasses, 'toast description classes should be present')
  assert.match(descriptionClasses, /text-sm/)
  assert.match(descriptionClasses, /font-medium/)
  assert.match(descriptionClasses, /break-words/)
})

test('toast typography resets global heading styles without important overrides', async () => {
  assert.match(toastSource, /import "\.\/toast\.css"/)
  const toastStyles = await readFile(new URL('./toast.css', import.meta.url), 'utf8')

  assert.match(toastStyles, /h2\[data-slot="toast-title"\]/)
  assert.match(toastStyles, /font-family:\s*var\(--font-family\)/)
  assert.match(toastStyles, /font-size:\s*0\.875rem/)
  assert.match(toastStyles, /font-weight:\s*500/)
  assert.match(toastStyles, /line-height:\s*1\.25rem/)
  assert.match(toastStyles, /margin:\s*0/)
  assert.doesNotMatch(toastStyles, /!important/)
})

test('toast status and close icons use a consistent 16px size', () => {
  assert.match(toastSource, /<XIcon className="size-4"/)
  assert.match(toastSource, /<CircleCheckIcon className="size-4/)
  assert.match(toastSource, /<InfoIcon className="size-4"/)
  assert.match(toastSource, /<TriangleAlertIcon className="size-4"/)
  assert.match(toastSource, /<OctagonXIcon className="size-4/)
  assert.match(toastSource, /<Loader2Icon className="size-4/)
})

test('loading toast animation respects reduced-motion preferences', () => {
  assert.match(
    toastSource,
    /<Loader2Icon className="size-4 animate-spin motion-reduce:animate-none"/,
  )
})

test('toast provider defaults to a 4-second timeout', () => {
  assert.match(
    toastSource,
    /function ToastProvider\(\{\s*timeout\s*=\s*4000,[\s\S]*?return <ToastPrimitive\.Provider timeout=\{timeout\} \{\.\.\.props\} \/>/,
  )
})
