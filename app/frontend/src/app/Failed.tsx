import { Button } from '@shared/ui/ui'
import { reloadPage } from './reload'

/**
 * What the page says when something in it breaks, or a part of it cannot be fetched because the server was stopped: in plain words, with a way to load the
 * page again. Beside a screen (`screen`) the bar and the name of the person stay, inside the main area. For the whole page (`page`) it is the page.
 * What a person decided is kept by the server.
 */
export function Failed({ frame }: { frame: 'page' | 'screen' }) {
  const broken = (
    <div className="dx-broken">
      <h1>This page could not go on</h1>
      <p role="alert">
        Something in the page failed, or a part of it could not be loaded. The server may have been stopped, or the App was updated while
        this page was open. Nothing you decided is lost: the server keeps it.
      </p>
      <Button variant="primary" onClick={reloadPage}>Load the page again</Button>
    </div>
  )
  return frame === 'page' ? <main id="dx-main" className="dx-main">{broken}</main> : broken
}
