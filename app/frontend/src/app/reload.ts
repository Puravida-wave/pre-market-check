/** Load the page again from the server. It is a function of its own so that a test can stand in for it: a browser's own reload cannot be replaced. */
export function reloadPage(): void {
  window.location.reload()
}
