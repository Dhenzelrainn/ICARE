import { GAME_CATEGORIES } from '../../../features/games/gameCategories.js'

export default function SuperAdminGamesActivities() {
  return (
    <section
      className="superadmin-page superadmin-games-activities-page"
      aria-labelledby="games-activities-title"
    >
      <header className="page-header superadmin-games-activities-header">
        <div>
          <h1 id="games-activities-title">Games &amp; Activities</h1>
          <p>The student learning area includes these categories.</p>
        </div>
      </header>

      <section aria-labelledby="games-activities-categories-title">
        <h2
          className="visually-hidden"
          id="games-activities-categories-title"
        >
          Learning categories
        </h2>
        <ul className="superadmin-games-activities-grid">
          {GAME_CATEGORIES.map(({ label, image, size }, index) => (
            <li
              className="superadmin-games-activities-card"
              key={label}
            >
              <img
                src={`/static/${image}`}
                width={size}
                height={size}
                alt=""
                loading={index === 0 ? 'eager' : 'lazy'}
                fetchPriority={index === 0 ? 'high' : 'auto'}
                decoding="async"
              />
              <p>{label}</p>
            </li>
          ))}
        </ul>
      </section>
    </section>
  )
}
