import { useState } from 'react'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '../../../components/ui/alert-dialog.jsx'
import { NativeSelect, NativeSelectOption } from '../../../components/ui/native-select.jsx'
import { batchLabel, suggestBatch } from '../../../features/admin/enrollment/enrollmentDecision.js'
import { requestJson } from '../../../lib/api.js'

export default function EnrollmentDecision({ application, onDecided }) {
  const { batches = [], preferred_session: preference, status } = application
  const suggested = suggestBatch(batches, preference)
  const [batchId, setBatchId] = useState(suggested?.id ?? '')
  const [reason, setReason] = useState('')
  const [pending, setPending] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (status !== 'Pending Review') {
    return (
      <section className="enrollment-detail__card enrollment-decision">
        <h3>Decision</h3>
        {status === 'Approved' && <p>Approved. Slot reserved in {application.assigned_batch}.</p>}
        {status === 'Rejected' && <p>Rejected. Reason: {application.decision_reason}</p>}
        {status !== 'Approved' && status !== 'Rejected' && <p>{status}.</p>}
      </section>
    )
  }

  const chosen = batches.find((batch) => batch.id === batchId)
  const missing = application.requirements.filter(
    (requirement) => requirement.kind === 'document' && !requirement.satisfied,
  ).length

  async function decide() {
    const decision = pending
    setPending(null)
    setBusy(true)
    setError('')
    try {
      await requestJson(`/api/admin/enrollment/applications/${application.id}/decision`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '',
        },
        body: JSON.stringify({
          revision: application.revision,
          decision,
          batch_id: decision === 'approve' ? batchId : null,
          reason: decision === 'reject' ? reason : '',
        }),
      })
      onDecided('')
    } catch (failure) {
      const message = failure.status ? failure.message : 'The decision was not saved. Try again.'
      // A conflict means the screen is out of date, so it reloads with the message.
      if (failure.status === 409) return onDecided(message)
      setError(message)
      setBusy(false)
    }
  }

  return (
    <section className="enrollment-detail__card enrollment-decision">
      <h3>Decision</h3>
      <p>Guardian’s preferred session: <strong>{preference || 'No preference'}</strong></p>
      {missing > 0 && <p className="enrollment-decision__warning">Documents not yet accepted: {missing}</p>}

      <form
        className="enrollment-decision__row"
        onSubmit={(event) => {
          event.preventDefault()
          setPending('approve')
        }}
      >
        <div className="enrollment-settings__field">
          <label htmlFor="decision-batch">Batch</label>
          <NativeSelect
            id="decision-batch"
            value={batchId}
            onChange={(event) => setBatchId(event.target.value)}
            disabled={!suggested}
            required
          >
            {!suggested && <NativeSelectOption value="">No open batch</NativeSelectOption>}
            {batches.map((batch) => (
              <NativeSelectOption key={batch.id} value={batch.id} disabled={batch.slots_left === 0}>
                {batchLabel(batch)}{batch.id === suggested?.id ? ' (suggested)' : ''}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <button type="submit" className="enrollment-settings__save" disabled={busy || !suggested}>
          Approve
        </button>
      </form>
      {!suggested && (
        <p>
          {batches.length
            ? 'All batches are full. Add capacity in Enrollment Settings.'
            : 'Set AM/PM and capacity in Enrollment Settings.'}
        </p>
      )}

      <form
        className="enrollment-decision__row"
        onSubmit={(event) => {
          event.preventDefault()
          if (reason.trim()) setPending('reject')
          else setError('Write a reason before rejecting.')
        }}
      >
        <div className="enrollment-settings__field">
          <label htmlFor="decision-reason">Reason for rejection</label>
          <textarea
            id="decision-reason"
            rows={3}
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required
          />
        </div>
        <button type="submit" className="enrollment-decision__reject" disabled={busy}>
          Reject
        </button>
      </form>
      {error && <p className="enrollment-settings__error" role="alert">{error}</p>}

      <AlertDialog open={pending !== null} onOpenChange={(open) => !open && setPending(null)}>
        <AlertDialogContent className="enrollment-decision__dialog">
          <AlertDialogHeader>
            <AlertDialogTitle>
              {pending === 'reject' ? 'Reject this application?' : 'Approve this application?'}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {pending === 'reject'
                ? 'The reason is saved with the application. No email is sent. You cannot undo this here.'
                : `One slot is reserved in ${chosen?.section} ${chosen?.name} (${chosen?.session_period}). You cannot undo this here.`}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className="enrollment-settings__secondary">Cancel</AlertDialogCancel>
            <AlertDialogAction className="enrollment-decision__confirm" onClick={decide}>
              {pending === 'reject' ? 'Reject' : 'Approve'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  )
}
