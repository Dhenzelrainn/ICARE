import assert from 'node:assert/strict'
import test from 'node:test'
import { formatMobile, isMobile, MOBILE_PATTERN } from './mobileNumber.js'

test('typed and pasted text keeps digits, a leading plus and no excess', () => {
  assert.equal(formatMobile('abc0917'), '0917')
  assert.equal(formatMobile(' (0917) 123-4567 '), '09171234567')
  assert.equal(formatMobile('+63 917 123 4567'), '+639171234567')
  assert.equal(formatMobile('0917123456789'), '09171234567')
  assert.equal(formatMobile('+6391712345678'), '+639171234567')
  assert.equal(formatMobile('09+17'), '0917')
})

test('only 09 with 11 digits or the +63 form is accepted', () => {
  for (const good of ['09171234567', '+639171234567']) assert.ok(isMobile(good), good)
  for (const bad of ['', '0917123456', '08171234567', '639171234567', '+638171234567']) {
    assert.ok(!isMobile(bad), bad)
  }
  // The browser reads the pattern attribute with the v flag.
  assert.ok(new RegExp(`^(?:${MOBILE_PATTERN})$`, 'v').test('+639171234567'))
})
