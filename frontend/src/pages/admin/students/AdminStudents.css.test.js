import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const styles = await readFile(new URL('./AdminStudents.css', import.meta.url), 'utf8')

test('Admin student table scrolls inside a bounded, keyboard-focusable region', () => {
  assert.match(
    styles,
    /\.role-shell \.admin-students-table-region\s*\{[^}]*max-width:\s*100%;[^}]*overflow-x:\s*auto;/,
  )
  assert.match(
    styles,
    /\.role-shell \.admin-students-table-region:focus-visible\s*\{[^}]*outline:\s*3px solid var\(--color-focus\);/,
  )
})

test('Admin student controls meet tap target size and search reflows on mobile', () => {
  assert.match(
    styles,
    /\.role-shell \.admin-students-search__field input,[\s\S]*?min-height:\s*44px;/,
  )
  assert.match(
    styles,
    /@media \(max-width: 520px\)[\s\S]*?\.role-shell \.admin-students-search form\s*\{[^}]*flex-direction:\s*column;/,
  )
})

test('Admin student detail fields reflow through tablet and mobile widths', () => {
  assert.match(
    styles,
    /@media \(max-width: 520px\)[\s\S]*?\.role-shell \.admin-student-detail-record dl\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\);/,
  )
  assert.match(
    styles,
    /@media \(min-width: 521px\) and \(max-width: 800px\)[\s\S]*?grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\);/,
  )
})
