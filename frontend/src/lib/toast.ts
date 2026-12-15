export interface Notice { message: string; tone: 'success' | 'error' }
export function notify(message: string, tone: Notice['tone'] = 'success') {
  window.dispatchEvent(new CustomEvent<Notice>('risklens-notice', { detail: { message, tone } }))
}
