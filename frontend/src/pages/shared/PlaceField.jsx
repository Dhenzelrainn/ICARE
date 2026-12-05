import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
  ComboboxValue,
} from '../../components/ui/combobox.jsx'

// The barangay dropdown with its own search box. The list is Pila's, from the server.
export default function BarangayField({ id, list, value, onChange, ...aria }) {
  const placeholder = list.items.length ? 'Select barangay' : list.failed ? 'List unavailable' : 'Loading list…'

  return (
    <>
      <Combobox items={list.items} value={value || null} onValueChange={(next) => onChange(next ?? '')} name={id}>
        <ComboboxTrigger id={id} className="enrollment-place__trigger" disabled={!list.items.length} {...aria}>
          <span className={value ? undefined : 'enrollment-place__placeholder'}>
            <ComboboxValue>{value || placeholder}</ComboboxValue>
          </span>
        </ComboboxTrigger>
        <ComboboxContent className="enrollment-place__popup">
          <ComboboxInput aria-label="Search barangay" placeholder="Search barangay" showTrigger={false} />
          <ComboboxEmpty>No match found.</ComboboxEmpty>
          <ComboboxList>
            {(item) => <ComboboxItem key={item} value={item} className="enrollment-place__item">{item}</ComboboxItem>}
          </ComboboxList>
        </ComboboxContent>
      </Combobox>
      {list.failed && (
        <p role="alert">
          The barangay list could not be loaded.{' '}
          <button type="button" id={`${id}-retry`} className="enrollment__change" onClick={list.retry}>
            Try again
          </button>
        </p>
      )}
    </>
  )
}
