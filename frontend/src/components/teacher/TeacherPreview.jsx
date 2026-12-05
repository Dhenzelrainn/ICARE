export function TeacherPreviewState({ title, children, role = 'status' }) {
  return (
    <section className="staff-state surface" role={role}>
      <h2>{title}</h2>
      <p>{children}</p>
    </section>
  )
}
