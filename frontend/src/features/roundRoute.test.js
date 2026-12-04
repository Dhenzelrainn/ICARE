import assert from 'node:assert/strict'
import test from 'node:test'
import { getRoundRoute } from './roundRoute.js'

test('each migrated round address opens its own game page', () => {
  for (const [path, expected] of [
    ['/colors/easy/2', { page: 'color', level: 'easy', round: 2 }],
    ['/colors/hard_round3', { page: 'color', level: 'hard', round: 3 }],
    ['/shapes/mediumshapes_r1', { page: 'shape', level: 'medium', round: 1 }],
    ['/opposites/extremeopp_r3.html', { page: 'quiz', game: 'opposites', level: 'extreme', round: 3 }],
    ['/weather/easyweather_r1.html', { page: 'quiz', game: 'weather', level: 'easy', round: 1 }],
    ['/numbers/hardnumbers_r2.html', { page: 'quiz', game: 'numbers', level: 'hard', round: 2 }],
    ['/animals/hardanimals_r2.html', { page: 'quiz', game: 'animals', level: 'hard', round: 2 }],
    ['/bodyparts/easybody_r1.html', { page: 'quiz', game: 'bodyparts', level: 'easy', round: 1 }],
    ['/daysmonths/mediumdays_r2.html', { page: 'quiz', game: 'daysmonths', level: 'medium', round: 2 }],
    ['/fruitsveg/extremefruits_r3.html', { page: 'quiz', game: 'fruitsveg', level: 'extreme', round: 3 }],
    ['/letters/mediumletters_r3', { page: 'letter', level: 'medium', round: 3 }],
  ]) {
    assert.deepEqual(getRoundRoute(path), expected, path)
  }
})

test('menus and mismatched names are not rounds', () => {
  for (const path of ['/numbers/hardnumbers.html', '/numbers/hardopp_r2.html', '/letters/easyletters', '/letters/easyletters_r4']) {
    assert.equal(getRoundRoute(path), null, path)
  }
})
