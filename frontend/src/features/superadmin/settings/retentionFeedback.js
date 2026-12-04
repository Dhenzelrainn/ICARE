// One toast per retention card: a new result replaces the previous one.
export function retentionFeedback(toastManager, id) {
  return {
    success(title) {
      toastManager.add({ id, type: 'success', title, priority: 'low', timeout: 5000 })
    },
    error(title) {
      toastManager.add({ id, type: 'error', title, priority: 'high', timeout: 6000 })
    },
    clear() {
      toastManager.close(id)
    },
  }
}
