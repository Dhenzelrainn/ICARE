import assert from 'node:assert/strict'
import test from 'node:test'
import { GAME_CATEGORIES } from './gameCategories.js'

test('shared game categories preserve the existing student routes and artwork', () => {
  assert.deepEqual(GAME_CATEGORIES, [
    { label: 'Colors', href: '/colors', image: 'colors.png', size: 512 },
    { label: 'Shapes', href: '/shapes', image: 'shapes.png', size: 500 },
    { label: 'Letters', href: '/letters', image: 'letters.png', size: 500 },
    { label: 'Animals', href: '/animals', image: 'animals.png', size: 500 },
    {
      label: 'Fruits & Vegetables',
      href: '/fruitsveg',
      image: 'fruitsveg.png',
      size: 500,
    },
    {
      label: 'Days & Months',
      href: '/daysmonths',
      image: 'daysmonth.png',
      size: 500,
    },
    {
      label: 'Seasons & Weather',
      href: '/weather',
      image: 'seasonsweather.png',
      size: 500,
    },
    {
      label: 'Opposites',
      href: '/opposites',
      image: 'opposites.png',
      size: 512,
    },
    { label: 'Numbers', href: '/numbers', image: 'numbers.png', size: 500 },
    {
      label: 'Body Parts',
      href: '/bodyparts',
      image: 'bodyparts.png',
      size: 500,
    },
  ])
})
