import { useEffect, useState } from 'react'
import { ArrowLeft, Lock } from 'lucide-react'
import { Button, buttonVariants } from '../../components/ui/button.jsx'
import { readMenuChoices } from '../../features/games/gameMenus.js'
import './ColorMenu.css'

export default function GameMenu({ menu }) {
  const [choices, setChoices] = useState(() => readMenuChoices(menu))
  useEffect(() => {
    readMenuChoices(menu, true)
    const refreshProgress = () => setChoices(readMenuChoices(menu))
    // Back/Forward can restore this page without remounting React.
    window.addEventListener('pageshow', refreshProgress)
    window.addEventListener('storage', refreshProgress)
    return () => {
      window.removeEventListener('pageshow', refreshProgress)
      window.removeEventListener('storage', refreshProgress)
    }
  }, [menu])

  return (
    <main className={`color-menu${menu.extreme ? ' color-menu--extreme' : ''}`} aria-labelledby="color-menu-heading">
      <header className="color-menu__header">
        {menu.back && (
          <a href={menu.back} className={buttonVariants({ variant: 'outline', className: 'color-menu__back' })}>
            <ArrowLeft aria-hidden="true" />
            Back
          </a>
        )}
      </header>
      <section className="color-menu__content">
        <h1 id="color-menu-heading">{menu.heading}</h1>
        {menu.subtitle && <p>{menu.subtitle}</p>}
        <ul className="color-menu__choices">
          {choices.map(({ label, href, locked }) => (
            <li key={href}>
              {locked ? (
                <Button disabled variant="outline" className="color-menu__choice">
                  <Lock aria-hidden="true" />
                  {label}
                  <span className="sr-only"> (locked)</span>
                </Button>
              ) : (
                <a href={href} className={buttonVariants({ variant: 'outline', className: 'color-menu__choice' })}>
                  {label}
                </a>
              )}
            </li>
          ))}
        </ul>
        {menu.note && <p className="color-menu__note">{menu.note}</p>}
        {menu.extraNote && <p>{menu.extraNote}</p>}
      </section>
    </main>
  )
}
