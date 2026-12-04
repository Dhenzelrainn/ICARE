import { useRef } from 'react'
import { UserRound } from 'lucide-react'
import { GAME_CATEGORIES } from '../../features/games/gameCategories.js'
import './StudentDashboard.css'

function StudentReadState({ error }) {
  return (
    <section
      className="student-dashboard-state"
      role={error ? 'alert' : 'status'}
      aria-labelledby="student-dashboard-state-title"
    >
      <h1 id="student-dashboard-state-title">
        {error ? 'Student information is unavailable' : 'Student dashboard'}
      </h1>
      <p>
        {error
          ? 'Student information is unavailable right now.'
          : 'No student record is linked to this account.'}
      </p>
    </section>
  )
}

export default function StudentDashboard({ previewData }) {
  const profileButtonRef = useRef(null)
  const profileDialogRef = useRef(null)
  const student = previewData?.student

  if (previewData?.readState !== 'ready' || !student) {
    return <StudentReadState error={previewData?.readState !== 'empty'} />
  }

  return (
    <section className="student-dashboard-page">
      <header className="student-dashboard-topbar">
        <p>
          Hi, <strong>{student.first_name}</strong>.
        </p>
        <button
          ref={profileButtonRef}
          className="student-dashboard-profile-trigger"
          type="button"
          aria-haspopup="dialog"
          aria-controls="studentProfileDialog"
          onClick={() => profileDialogRef.current?.showModal()}
        >
          <UserRound aria-hidden="true" size={20} />
          Profile
        </button>
      </header>

      <header className="student-dashboard-heading">
        <div>
          <h1>Pick a game</h1>
          <p>Choose a picture to play.</p>
        </div>
        <img
          className="student-dashboard-banner"
          src="/static/Games.png"
          width="612"
          height="408"
          fetchPriority="high"
          alt=""
          aria-hidden="true"
        />
      </header>

      <section aria-labelledby="student-games-title">
        <h2 className="visually-hidden" id="student-games-title">
          Game choices
        </h2>
        <ul className="student-game-grid">
          {GAME_CATEGORIES.map(({ label, href, image, size }) => (
            <li key={href}>
              <a className="student-game-card" href={href}>
                <span className="student-game-card__image">
                  <img
                    src={`/static/${image}`}
                    width={size}
                    height={size}
                    alt=""
                  />
                </span>
                <span className="student-game-card__label">{label}</span>
              </a>
            </li>
          ))}
        </ul>
      </section>

      <dialog
        ref={profileDialogRef}
        className="student-profile-dialog"
        id="studentProfileDialog"
        aria-labelledby="student-profile-title"
        aria-describedby="student-profile-note"
        onClose={() => profileButtonRef.current?.focus()}
      >
        <form method="dialog">
          <h2 id="student-profile-title">Your profile</h2>
          <p className="student-profile-dialog__name">
            {student.first_name} {student.last_name}
          </p>
          <p id="student-profile-note">
            Only your name is available in this view.
          </p>
          <button
            className="student-profile-dialog__close"
            type="submit"
            autoFocus
          >
            Close profile
          </button>
        </form>
      </dialog>
    </section>
  )
}
