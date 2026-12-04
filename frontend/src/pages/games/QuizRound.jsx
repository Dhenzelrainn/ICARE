import { useEffect, useReducer, useRef } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { completeGameRound, saveRoundWin } from '../../features/games/gameProgress.js'
import { createQuizRound, updateQuizRound } from '../../features/games/quizRound.js'
import { weatherIcons, weatherNames } from '../../features/games/weatherQuestions.js'
import './ColorMenu.css'
import './ColorRound.css'
import './ShapeRound.css'
import './QuizRound.css'

const weatherIconLabels = new Map(weatherIcons.map((icon, index) => [icon, weatherNames.easy[0][index].toLowerCase()]))
const games = {
  animals: { name: 'Animals', stem: 'animals' },
  bodyparts: { name: 'Body Parts', stem: 'body' },
  daysmonths: { name: 'Days & Months', stem: 'days' },
  fruitsveg: { name: 'Fruits & Vegetables', stem: 'fruits' },
  opposites: { name: 'Opposites', stem: 'opp', progressKey: 'oppProgress' },
  numbers: { name: 'Numbers', stem: 'numbers', progressKey: 'numbersProgress' },
  weather: { name: 'Weather', stem: 'weather', progressKey: 'weatherProgress' },
}

export default function QuizRound({ game, level, round }) {
  const [state, dispatch] = useReducer(updateQuizRound, { game, level, round }, createQuizRound)
  const { index, seconds, score, mistakes, phase, questions, feedback, correct, praise, mistakeLimit, rules } = state
  const { prompt, display, options, spoken } = questions[index]
  const nextButton = useRef(null)
  const firstChoice = useRef(null)
  const resultHeading = useRef(null)
  const isOpposites = game === 'opposites'
  const isWeather = game === 'weather'
  const countsItems = isWeather || Boolean(rules)
  const { name: gameName, stem, progressKey } = games[game]
  const menuPath = `/${game}/${level}${stem}.html`
  const total = questions.length
  const isFinished = phase === 'failed' || phase === 'complete'
  const title = `${level[0].toUpperCase()}${level.slice(1)} ${gameName}: Round ${round}`
  let result = countsItems ? `Tapos na! Score mo ${score} sa ${total}.` : `Tapos na! Score: ${score} / ${total}`
  if (rules?.done) result = rules.done
  const speaksPicture = isWeather && (level === 'hard' || level === 'extreme')
  const spokenPrompt = spoken ?? (level === 'medium' ? `${display} ${prompt}` : prompt)
  let announcement = spokenPrompt
  if (feedback) announcement = rules ? rules.wrong ?? feedback : 'Mali, subukan muli.'
  if (correct) announcement = praise
  if (phase === 'failed') announcement = rules ? feedback : `${feedback} Talo sa round na ito. Babalik tayo sa menu.`
  // The slash in the on-screen score reads badly aloud.
  if (phase === 'complete') announcement = countsItems ? result : `Tapos na. Naka ${score} ka sa ${total}.`

  useEffect(() => {
    if (phase !== 'question' || rules?.seconds === null) return
    const timer = window.setInterval(() => dispatch({ type: 'tick', index }), 1000)
    return () => window.clearInterval(timer)
  }, [index, phase, rules])

  useEffect(() => {
    if (phase === 'complete') {
      if (progressKey) completeGameRound(progressKey, level, round)
      else saveRoundWin(game, level, round)
    }
    if (phase === 'complete' || phase === 'failed') resultHeading.current?.focus()
    else if (phase === 'feedback') nextButton.current?.focus()
    else if (index > 0) firstChoice.current?.focus()
  }, [game, index, level, phase, progressKey, round])

  useEffect(() => {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) return
    const utterance = new window.SpeechSynthesisUtterance(announcement)
    utterance.lang = 'tl-PH'
    utterance.rate = 0.95
    utterance.pitch = 1.2
    window.speechSynthesis.speak(utterance)
    return () => window.speechSynthesis.cancel()
  }, [announcement, index, mistakes, phase])

  return (
    <main className="color-menu color-round shape-round quiz-round" aria-labelledby="quiz-round-heading">
      <header>
        <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-menu__back' })}>
          <ArrowLeft aria-hidden="true" /> Back
        </a>
      </header>
      <section className="color-round__content">
        <h1 id="quiz-round-heading">{title}</h1>
        <div className="color-round__stats">
          <span>{countsItems ? `Item ${index + 1} of ${total}` : `Tanong ${index + 1} / ${total}`}</span>
          {seconds !== null && <span role="timer" aria-label="Time remaining">⏳ {seconds}s</span>}
          <span>Score: {score}</span>
          <span>Mistakes: {mistakes}{mistakeLimit !== null && ` / ${mistakeLimit}`}</span>
        </div>
        {isFinished ? (
          <div className="quiz-round__result">
            <h2 ref={resultHeading} tabIndex={-1}>{phase === 'complete' ? result : feedback}</h2>
            <a href={menuPath} className={buttonVariants({ variant: 'outline', className: 'color-round__action' })}>Exit</a>
          </div>
        ) : (
          <>
            <div id="quiz-round-prompt" className="color-round__prompt" lang="tl">
              {isWeather && level === 'medium' && <p className="quiz-round__story">{display}</p>}
              <p>{prompt}</p>
              {isOpposites && <span className="quiz-round__word">{display}</span>}
              {(speaksPicture || (rules && display)) && <span className="shape-round__target">{display}</span>}
              {game === 'numbers' && <span className="quiz-round__count">{display}</span>}
            </div>
            <div className="shape-round__choices" role="group" aria-labelledby="quiz-round-prompt">
              {options.map((option, position) => (
                <Button
                  key={option}
                  type="button"
                  variant="outline"
                  className={`shape-round__choice${weatherIconLabels.has(option) ? ' quiz-round__icon' : ''}`}
                  aria-label={weatherIconLabels.get(option)}
                  disabled={phase !== 'question'}
                  ref={position === 0 ? firstChoice : null}
                  onClick={() => dispatch({ type: 'choose', index, option })}
                >
                  {option}
                </Button>
              ))}
            </div>
            <p className="color-round__feedback" role="status" data-correct={correct}>{feedback}</p>
            <div className="color-round__next">
              {phase === 'feedback' && (
                <Button ref={nextButton} variant="outline" className="color-round__action" onClick={() => dispatch({ type: 'next' })}>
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
