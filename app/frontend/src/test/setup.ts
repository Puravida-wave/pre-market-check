import { cleanup } from '@testing-library/react'
import { act } from 'react'
import { afterEach } from 'vitest'

// The production build of React has no act(). The shell may say NODE_ENV=production, and the config answers with test.env, but a runner that
// bypasses the config would otherwise fail with a message about act and not about the cause.
if (typeof act !== 'function') throw new Error('The tests need the development build of React: run them with NODE_ENV=test (npm test does).')

// React says "not wrapped in act" for an update that Testing Library did not start. Testing Library switches this off while it waits.
Reflect.set(globalThis, 'IS_REACT_ACT_ENVIRONMENT', true)

// jsdom has no showModal() or close() on a dialog. These do what the page needs of them: the dialog is open while it has the attribute, and closing it
// says so, as the browser does. A test that runs in node (the rules, which read the source and draw no page) has no dialog to patch.
if (typeof HTMLDialogElement !== 'undefined') {
  Object.assign(HTMLDialogElement.prototype, {
    showModal(this: HTMLDialogElement) {
      this.setAttribute('open', '')
    },
    close(this: HTMLDialogElement) {
      this.removeAttribute('open')
      this.dispatchEvent(new Event('close'))
    },
  })
}

afterEach(() => cleanup())
