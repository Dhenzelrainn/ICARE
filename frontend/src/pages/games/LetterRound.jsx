import { useEffect, useReducer, useRef, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { Input } from '../../components/ui/input.jsx'
import { completeGameRound } from '../../features/games/gameProgress.js'
import { createLetterRound, updateLetterRound } from '../../features/games/letterRound.js'
import './ColorMenu.css'
import './ColorRound.css'
import './ShapeRound.css'
import './QuizRound.css'
import './LetterRound.css'

function spokenPrompt({ level, round, vowelOnly }, word) {
  if (level === 'hard' || level === 'extreme') return 'Anong letra ang nawawala sa salitang ito?'
  const kind = vowelOnly || (level === 'easy' && round === 2) ? 'patinig' : 'letra'
  return `Ano ang nawawalang ${kind} sa salitang ${word}?`
}

function praise({ level, round }) {
  if (level === 'easy') return round === 1 ? 'Tama! Galing!' : 'Tama!'
  return level === 'medium' ? 'Tama!' : 'Tama! Magaling.'
}

function wrongSpeech({ level, round }) {
  if (level === 'easy') return round === 1 ? 'Mali!' : 'Mali, subukan ulit.'
  if (level === 'medium') return round === 3 ? 'Mali, subukan muli.' : 'Mali, subukan ulit.'
  return 'Mali, subukan muli.'
}

function failureSpeech({ level, round, feedback }) {
  if (level === 'easy') return round === 1 ? 'Talo ka.' : 'Talo ka. Subukan mo ulit.'
  if (level === 'medium') return round === 1 ? 'Hindi mo natapos ang round.' : feedback
  return `${feedback} Talo sa round na ito. Babalik tayo sa menu.`
}

function finishText({ level, round, score, items }) {
  if (level === 'easy' || level === 'medium') {
    const heading = `Natapos mo ang Round ${round}! Score: ${score}`
    const cheer = round === 1 ? 'Ang galing!' : 'Magaling!'
    return { heading, speech: level === 'medium' ? `Natapos mo ang Round ${round}! ${cheer}` : heading }
  }
  const total = `Naka-${score} tama ka sa ${items.length}.`
  if (round < 3) return { heading: 'Round Complete!', speech: `Ang galing! Natapos mo ang round. ${total}` }
  const cheer = level === 'hard' ? 'Grabe, ang galing!' : 'Astig!'
  return {
    heading: `${level === 'hard' ? 'Hard' : 'Extreme'} Difficulty Complete!`,
    speech: `${cheer} Natapos mo ang ${level} difficulty. ${total}`,
  }
}

export default function LetterRound({ level, round }) {
  const [state, dispatch] = useReducer(updateLetterRound, { level, round }, createLetterRound)
  const { index, seconds, score, mistakes, mistakeLimit, mode, phase, items, feedback, correct, advanceAfter } = state
  const { word, picture, display, choices } = items[index]
  const [answer, setAnswer] = useState('')
  const input = useRef(null)
  const nextButton = useRef(null)
  const resultHeading = useRef(null)
  const menuPath = `/letters/${level}letters`
  const title = `${level[0].toUpperCase()}${level.slice(1)} Letters: Round ${round}`
  const isFinished = phase === 'failed' || phase === 'complete'
  const result = finishText(state)
  let announcement = spokenPrompt(state, word)
  if (feedback === 'Vowel lang!') announcement = feedback
  else if (feedback) announcement = wrongSpeech(state)
  if (correct) announcement = praise(state)
  if (phase === 'failed') announcement = failureSpeech(state)
  if (phase === 'complete') announcement = result.speech

  useEffect(() => {
    if (phase !== 'question') return
    const timer = window.setInterval(() => dispatch({ type: 'tick', index }), 1000)
    return () => window.clearInterval(timer)
  }, [index, phase])

  useEffect(() => {
    if (phase !== 'feedback' || !advanceAfter) return
    const timeout = window.setTimeout(() => {
      setAnswer('')
      dispatch({ type: 'next' })
    }, advanceAfter)
    return () => window.clearTimeout(timeout)
  }, [advanceAfter, phase])

  useEffect(() => {
    if (phase === 'complete') completeGameRound('lettersProgress', level, round)
    if (isFinished) resultHeading.current?.focus()
    else if (phase === 'feedback') nextButton.current?.focus()
    else input.current?.focus()
  }, [index, isFinished, level, phase, round])

  useEffect(() => {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return
    const utterance = new window.SpeechSynthesisUtterance(announcement)
    utterance.lang = 'tl-PH'
    utterance.rate = 0.95
    utterance.pitch = 1.1
    window.speechSynthesis.speak(utterance)
    return () => window.speechSynthesis.cancel()
  }, [announcement, index, mistakes, phase])

  function choose(letter) {
    dispatch({ type: 'choose', index, letter })
  }

  function submit(event) {
    event.preventDefault()
    choose(answer)
    if (answer !== items[index].answer) {
      // The box holds one letter, so a wrong one must be cleared before the next try.
      setAnswer('')
      input.current.focus()
    }
  }

  function next() {
    setAnswer('')
    dispatch({ type: 'next' })
  }

  return (
    <main className="color-menu color-round shape-round quiz-round letter-round" aria-labelledby="letter-round-heading">
      <header>
        <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-menu__back' })}>
          <ArrowLeft aria-hidden="true" /> Back
        </a>
      </header>
      <section className="color-round__content">
        <h1 id="letter-round-heading">{title}</h1>
        <div className="color-round__stats">
          <span>Salita {index + 1} / {items.length}</span>
          <span role="timer" aria-label="Time remaining">⏳ {seconds}s</span>
          <span>Score: {score}</span>
          <span>Mistakes: {mistakes} / {mistakeLimit}</span>
        </div>
        {isFinished ? (
          <div className="quiz-round__result">
            <h2 ref={resultHeading} tabIndex={-1}>{phase === 'complete' ? result.heading : feedback}</h2>
            <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-round__action' })}>Exit</a>
          </div>
        ) : (
          <>
            <div className="color-round__prompt">
              {picture && <span className="shape-round__target" aria-hidden="true">{picture}</span>}
              <span className="letter-round__word">{display}</span>
            </div>
            {mode === 'type' ? (
              <form className="letter-round__form" onSubmit={submit}>
                <Input
                  ref={input}
                  className="letter-round__input"
                  aria-label="Missing letter"
                  autoComplete="off"
                  maxLength={1}
                  value={answer}
                  readOnly={phase !== 'question'}
                  onChange={event => setAnswer(event.target.value.toUpperCase())}
                />
                <Button type="submit" variant="outline" className="color-round__action" disabled={phase !== 'question'}>
                  Submit
                </Button>
              </form>
            ) : (
              <div className="letter-round__choices" role="group" aria-label="Letter choices">
                {choices.map(letter => (
                  <Button
                    key={letter}
                    type="button"
                    variant="outline"
                    className="shape-round__choice"
                    disabled={phase !== 'question'}
                    onClick={() => choose(letter)}
                  >
                    {letter}
                  </Button>
                ))}
              </div>
            )}
            <p className="color-round__feedback" role="status" data-correct={correct}>{feedback}</p>
            <div className="color-round__next">
              {phase === 'feedback' && !advanceAfter && (
                <Button ref={nextButton} variant="outline" className="color-round__action" onClick={next}>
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
