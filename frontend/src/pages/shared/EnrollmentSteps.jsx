import { enrollmentSteps } from '../../features/shared/enrollmentSteps.js'

// `current` equal to the step count means every step is done.
export function StepList({ current }) {
  return (
    <ol className="enrollment-steps" aria-label="Enrollment steps">
      {enrollmentSteps.map((step, index) => {
        const state = index < current ? 'done' : index === current ? 'current' : 'todo'
        return (
          <li key={step.title} className={`is-${state}`} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="enrollment-steps__marker" aria-hidden="true">
              {state === 'done' ? (
                <svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" pathLength="1" /></svg>
              ) : index + 1}
            </span>
            <span className="enrollment-steps__text">
              <span className="enrollment-steps__title">{step.title}</span>
              <span className="enrollment-steps__summary">{step.summary}</span>
              {state === 'done' && <span className="sr-only">Completed</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

export function StepProgress({ current, children }) {
  const total = enrollmentSteps.length
  return (
    <div className="enrollment-progress">
      <p>Step {Math.min(current + 1, total)} of {total}</p>
      {children}
      <div aria-hidden="true">
        {enrollmentSteps.map((step, index) => (
          <span key={step.title} className={index <= current ? 'is-filled' : undefined} />
        ))}
      </div>
    </div>
  )
}

// Decorative schoolhouse supplied by the user.
export function SchoolArt() {
  return (
    <img
      className="enrollment-art"
      src="/static/Colorful%20Daycare%20House%20Icon.png"
      alt=""
      width="1536"
      height="1024"
      loading="lazy"
    />
  )
}
