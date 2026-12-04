import { SuperAdminSearchField } from './SuperAdminSearchField.jsx'
import {
  NativeSelect,
  NativeSelectOption,
} from '../../ui/native-select.jsx'

export function StudentFilters({
  searchInput,
  onSearchChange,
  yearInput,
  onYearChange,
  availableYears,
  archived,
}) {
  return (
    <section
      className="admin-accounts-toolbar superadmin-records-toolbar"
      aria-labelledby="student-filters-title"
    >
      <h2 id="student-filters-title">
        {archived ? 'All archived students' : 'All students'}
      </h2>
      <form
        className="admin-accounts-toolbar__controls superadmin-records-toolbar__controls--filters"
        role="search"
        aria-label="Filter student records"
        onSubmit={(event) => event.preventDefault()}
      >
        <div className="superadmin-records-toolbar__field superadmin-records-toolbar__field--search superadmin-students-filters__field">
          <label htmlFor="student-search">Search</label>
          <div className="admin-accounts-search-field">
            <SuperAdminSearchField
              id="student-search"
              placeholder="Name, section, or student ID"
              value={searchInput}
              onChange={onSearchChange}
              onClear={() => onSearchChange('')}
            />
          </div>
        </div>
        <div className="superadmin-records-toolbar__field superadmin-students-filters__field superadmin-records-toolbar__field--year">
          <label htmlFor="student-year">Year</label>
          <NativeSelect
            id="student-year"
            className="w-full superadmin-records-year-select"
            name="year"
            value={yearInput}
            onChange={(event) => onYearChange(event.target.value)}
          >
            <NativeSelectOption value="">All years</NativeSelectOption>
            {availableYears.map((year) => (
              <NativeSelectOption key={year} value={year}>{year}</NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </form>
    </section>
  )
}
