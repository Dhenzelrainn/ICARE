import { useEffect, useReducer, useRef } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { completeGameRound } from '../../features/games/gameProgress.js'
import { createShapeRound, makeShapeQuestion, shapeItemCount, updateShapeRound } from '../../features/games/shapeRound.js'
import './ColorMenu.css'
import './ColorRound.css'
import './ShapeRound.css'

const actionClass = buttonVariants({ variant: 'outline', className: 'color-round__action' })

export default function ShapeRound({ level, round }) {
  const [state, dispatch] = useReducer(updateShapeRound, { level, round }, createShapeRound)
  const { index, phase, seconds, mistakes, score, maxMistakes, question, feedback, correct } = state
  const [target, glyph] = question.target
  const nextButton = useRef(null)
  const firstChoice = useRef(null)
  const resultHeading = useRef(null)
  const isEasy = level === 'easy'
  const isExtreme = level === 'extreme'
  const isHardFinal = level === 'hard' && round === 3
  const showShape = isEasy || isHardFinal
  const isFinished = phase === 'failed' || phase === 'complete'
  const showResultScore = isExtreme || (isEasy ? round > 1 : phase === 'complete')
  const menuPath = `/shapes/${level}shapes`
  const levelLabel = level[0].toUpperCase() + level.slice(1)
  const title = `${levelLabel} Shapes: Round ${round}`
  const completed = `Natapos mo ang ${isEasy ? '' : `${levelLabel} `}Round ${round}!`
  const failed = isHardFinal ? 'Masyadong maraming mali.' : 'Talo ka! Subukan ulit!'
  let exitLabel = 'Exit'
  if (!isExtreme && !isHardFinal) {
    if (phase === 'complete') exitLabel = isEasy && round === 3 ? 'Done' : 'Continue'
    else if (!isEasy) exitLabel = 'Back'
  }
  let prompt = `Hanapin ang hugis ${target.toLowerCase()}`
  if (showShape) prompt = 'Ano ang pangalan ng shape na ito?'
  if (isExtreme) prompt = `Piliin ang: ${target}`
  const spokenPrompt = isHardFinal ? `Piliin ang ${target.toLowerCase()}` : prompt
  const announcement = isFinished ? (phase === 'complete' ? completed : failed) : (feedback || spokenPrompt)

  useEffect(() => {
    if (phase !== 'question') return
    const timer = window.setInterval(() => dispatch({ type: 'tick', index }), 1000)
    return () => window.clearInterval(timer)
  }, [index, phase])

  useEffect(() => {
    if (phase === 'complete') completeGameRound('shapesProgress', level, round)
    if (phase === 'complete' || phase === 'failed') resultHeading.current?.focus()
    else if (phase === 'feedback') nextButton.current?.focus()
    else if (index > 0) firstChoice.current?.focus()
  }, [index, level, phase, round])

  useEffect(() => {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return
    const utterance = new window.SpeechSynthesisUtterance(announcement)
    utterance.lang = 'tl-PH'
    utterance.rate = 0.95
    window.speechSynthesis.speak(utterance)
    return () => window.speechSynthesis.cancel()
  }, [announcement, index, mistakes, phase])

  function choose(name) {
    const nextQuestion = isExtreme && name === target ? makeShapeQuestion({ level, round }, index + 1) : undefined
    dispatch({ type: 'choose', index, name, question: nextQuestion })
  }

  function advance() {
    const nextQuestion = index + 1 < shapeItemCount ? makeShapeQuestion({ level, round }, index + 1) : undefined
    dispatch({ type: 'next', question: nextQuestion })
  }

  return (
    <main className="color-menu color-round shape-round" aria-labelledby="shape-round-heading">
      <header>
        <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-menu__back' })}>
          <ArrowLeft aria-hidden="true" /> Back
        </a>
      </header>
      <section className="color-round__content">
        {isFinished ? (
          <>
            <h1 id="shape-round-heading" ref={resultHeading} tabIndex={-1}>{phase === 'complete' ? completed : failed}</h1>
            {phase === 'failed' && isHardFinal && <p>Subukan mo ulit!</p>}
            {isExtreme && <p>Score: {score}</p>}
            {!isExtreme && showResultScore && (
              <p>
                {isHardFinal ? 'Tamang Sagot' : 'Score'}: {isEasy ? shapeItemCount - mistakes : score} / {shapeItemCount}
              </p>
            )}
            {!isExtreme && (isEasy || phase === 'complete') && <p>Mistakes: {mistakes} / {maxMistakes}</p>}
            <div className="shape-round__actions">
              {isExtreme && (
                <a className={actionClass} href={round < 3 ? `/shapes/extremeshapes_r${round + 1}` : menuPath}>
                  {round < 3 ? 'Next Round' : 'Finish'}
                </a>
              )}
              <a className={actionClass} href={menuPath}>{exitLabel}</a>
            </div>
          </>
        ) : (
          <>
            <h1 id="shape-round-heading">{title}</h1>
            <div className="color-round__stats">
              {!isExtreme && <span>Item {index + 1} of {shapeItemCount}</span>}
              <span role="timer" aria-label="Time remaining">⏳ {seconds}s</span>
              {!showShape && <span>Score: {score}</span>}
              <span>Mistakes: {mistakes} / {maxMistakes}</span>
            </div>
            <p id="shape-round-prompt" className="color-round__prompt" lang="tl">{prompt}</p>
            {showShape && <div className="shape-round__target">{glyph}</div>}
            <div className="shape-round__choices" data-symbols={!showShape} role="group" aria-labelledby="shape-round-prompt">
              {question.options.map(([name, symbol], position) => (
                <Button
                  key={name}
                  type="button"
                  variant="outline"
                  className="shape-round__choice"
                  aria-label={name}
                  disabled={phase !== 'question'}
                  ref={position === 0 ? firstChoice : null}
                  onClick={() => choose(name)}
                >
                  {showShape ? name : symbol}
                </Button>
              ))}
            </div>
            <p className="color-round__feedback" data-correct={correct} role="status">{feedback}</p>
            <div className="color-round__next">
              {phase === 'feedback' && (
                <Button ref={nextButton} variant="outline" className="color-round__action" onClick={advance}>
                  Next
                </Button>
              )}
            </div>
          </>
        )}
      </section>
    </main>
  )
}
