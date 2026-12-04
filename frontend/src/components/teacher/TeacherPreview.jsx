export function TeacherPreviewState({ title, children, role = 'status' }) {
  return (
    <section className="teacher-preview-state surface" role={role}>
      <h2>{title}</h2>
      <p>{children}</p>
    </section>
  )
}
