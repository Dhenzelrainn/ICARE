import { useEffect, useReducer, useRef } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { completeColorRound } from '../../features/games/colorMenus.js'
import { createColorRound, updateColorRound } from '../../features/games/colorRound.js'
import './ColorMenu.css'
import './ColorRound.css'

const completionMessages = {
  easy: {
    1: (score, total) => `Tapos na ang round. Ang score mo ay ${score} sa ${total}.`,
    2: (score, total) => `Natapos mo ang Round 2. Ang score mo ay ${score} sa ${total}.`,
    3: (score, total) => `Natapos mo ang Round 3. Score ${score} sa ${total}.`,
  },
  medium: {
    1: (score, total) => `Natapos mo ang Round 1! Score ${score} sa ${total}.`,
    2: (score, total) => `Natapos mo ang Round 2! Score ${score} sa ${total}.`,
    3: (score, total) => `Natapos mo ang Round 3. Score ${score} sa ${total}.`,
  },
  hard: {
    1: (score, total) => `Natapos mo ang Round 1! Score ${score} sa ${total}.`,
    2: (score, _total, mistakes) => `Natapos mo ang round! Score ${score}. Mali: ${mistakes}.`,
    3: () => 'Natapos mo ang Hard Round 3! Magaling!',
  },
}

const easyVoice = { rate: 0.95, pitch: 1.2, wrong: 'Mali!' }
const hardVoice = { rate: 1, pitch: 1 }
const extremeVoice = { rate: 1, pitch: 1.2 }
const mediumVoices = {
  1: { rate: 0.88, pitch: 1, wrong: 'Mali!' },
  2: { rate: 0.88, pitch: 1.3, wrong: 'Mali, subukan muli.' },
  3: { rate: 0.95, pitch: 1.2, wrong: 'Mali.' },
}

function getAnnouncement({ level, round, phase, feedback, target, score, total, mistakes, wrong }) {
  if (phase === 'complete') {
    if (level === 'extreme') return `Natapos mo ang Extreme Round ${round}!`
    return completionMessages[level][round](score, total, mistakes)
  }
  if (phase === 'failed') {
    if (level === 'extreme') return feedback
    return level === 'medium' ? 'Tatlong mali. Babalik tayo sa Medium menu.' : 'Mali!'
  }
  if (phase === 'feedback') return feedback === 'Tama!' ? feedback : (wrong ?? feedback)
  return `Piliin ang kulay ${target}`
}

export default function ColorRound({ level, round }) {
  const [state, dispatch] = useReducer(updateColorRound, { level, round }, createColorRound)
  const { index, seconds, mistakes, score, phase, feedback, questions, rules } = state
  const { target, options } = questions[index]
  const total = questions.length
  const isHard = level === 'hard'
  const isExtreme = level === 'extreme'
  const isHardFinal = isHard && round === 3
  const usesHardLayoutLabels = isHard && !isHardFinal
  const autoExitOnSuccess = isExtreme && round === 2
  const showMistakes = level === 'easy' || (level === 'medium' && round === 3)
  const levelLabel = level[0].toUpperCase() + level.slice(1)
  const menuPath = `/colors/${level}colors`
  const voice = { easy: easyVoice, medium: mediumVoices[round], hard: easyVoice, extreme: extremeVoice }[level]
  const { rate, pitch, wrong } = usesHardLayoutLabels ? hardVoice : voice
  const exitLabels = { easy: `Exit Round ${round}`, medium: 'Exit Round', hard: 'Exit', extreme: 'Back to Extreme Menu' }
  let pageClass = 'color-menu color-round'
  if (isExtreme) pageClass += round === 3 ? ' color-round--extreme-final' : ' color-menu--extreme'
  const nextButton = useRef(null)
  const firstChoice = useRef(null)
  const resultHeading = useRef(null)

  useEffect(() => {
    if (phase !== 'question') return
    const timer = window.setInterval(() => dispatch({ type: 'tick', index }), 1000)
    return () => window.clearInterval(timer)
  }, [index, phase])

  useEffect(() => {
    if (phase === 'complete') {
      completeColorRound(level, round)
      resultHeading.current?.focus()
    } else if (phase === 'feedback') {
      nextButton.current?.focus()
    } else if (phase === 'question' && index > 0) {
      firstChoice.current?.focus()
    }
  }, [index, level, phase, round])

  useEffect(() => {
    let delay
    if (phase === 'failed') delay = isExtreme || round === 3 ? 700 : 800
    else if (phase === 'complete' && autoExitOnSuccess) delay = 900
    else return

    const exitTimer = window.setTimeout(() => window.location.assign(menuPath), delay)
    return () => window.clearTimeout(exitTimer)
  }, [autoExitOnSuccess, isExtreme, menuPath, phase, round])

  const announcement = getAnnouncement({ level, round, phase, feedback, target, score, total, mistakes, wrong })

  useEffect(() => {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return
    const utterance = new window.SpeechSynthesisUtterance(announcement)
    utterance.lang = 'tl-PH'
    utterance.rate = rate
    utterance.pitch = pitch
    window.speechSynthesis.speak(utterance)
    return () => window.speechSynthesis.cancel()
  }, [announcement, rate, pitch])

  return (
    <main className={pageClass} aria-labelledby="color-round-heading">
      <header>
        <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-menu__back' })}>
          <ArrowLeft aria-hidden="true" />
          Back
        </a>
      </header>
      {phase === 'complete' ? (
        <section className="color-round__content">
          <h1 id="color-round-heading" tabIndex={-1} ref={resultHeading}>Round Complete!</h1>
          {isHardFinal || isExtreme ? (
            <p>You completed {levelLabel} Round {round}!</p>
          ) : (
            <>
              <p>Final Score: {score} / {total}</p>
              <p>Total Mistakes: {mistakes}</p>
            </>
          )}
          {!autoExitOnSuccess && (
            <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-round__action' })}>
              {exitLabels[level]}
            </a>
          )}
        </section>
      ) : (
        <section className="color-round__content">
          <h1 id="color-round-heading">
            {levelLabel}: {usesHardLayoutLabels ? 'Colors' : `Round ${round}`}
          </h1>
          <div className="color-round__stats">
            <span>{usesHardLayoutLabels ? 'Round' : 'Item'} {index + 1} of {total}</span>
            <span role="timer" aria-label="Time remaining">{usesHardLayoutLabels ? `Time: ${seconds}` : `⏳ ${seconds}s`}</span>
            {!isHardFinal && <span>Score: {score}</span>}
            {showMistakes && <span>Mistakes: {mistakes} / {rules.maxMistakes}</span>}
          </div>
          <p className="color-round__prompt" id="color-round-prompt" lang="tl">
            Piliin ang kulay <span lang="en">{usesHardLayoutLabels ? target.toUpperCase() : target}</span>
          </p>
          <div className="color-round__options" role="group" aria-labelledby="color-round-prompt">
            {options.map(({ name, hex }, position) => (
              <button
                key={name}
                type="button"
                className="color-round__swatch"
                aria-label={name}
                disabled={phase !== 'question'}
                ref={position === 0 ? firstChoice : null}
                style={{ backgroundColor: hex }}
                onClick={() => dispatch({ type: 'choose', name })}
              />
            ))}
          </div>
          <p className="color-round__feedback" data-correct={feedback === 'Tama!'} role="status">
            {feedback}
          </p>
          <div className="color-round__next">
            {phase === 'feedback' && (
              <Button ref={nextButton} variant="outline" className="color-round__action" onClick={() => dispatch({ type: 'next' })}>
                Next
              </Button>
            )}
          </div>
        </section>
      )}
    </main>
  )
}
