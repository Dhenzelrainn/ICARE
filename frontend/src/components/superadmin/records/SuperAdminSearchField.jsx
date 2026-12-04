import { Search, X } from 'lucide-react'
import { Button } from '../../ui/button.jsx'
import { Input } from '../../ui/input.jsx'

export function SuperAdminSearchField({
  id,
  placeholder,
  value,
  onChange,
  onClear,
}) {
  return (
    <div className="superadmin-record-search-field">
      <Search
        className="superadmin-record-search-icon"
        aria-hidden="true"
        size={20}
      />
      <Input
        id={id}
        className="superadmin-record-search-input"
        type="search"
        name="search"
        autoComplete="off"
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      {value && (
        <Button
          className="superadmin-record-search-clear"
          variant="ghost"
          size="icon-lg"
          type="button"
          aria-label="Clear search"
          onClick={onClear}
        >
          <X aria-hidden="true" size={16} />
        </Button>
      )}
    </div>
  )
}
