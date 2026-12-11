import './placeholder.css'

/** The first cards of a screen the placeholder draws, one for each of its first parts: enough to fill the window before the screen is read. */
const PARTS = [{ key: 'first' }, { key: 'second' }, { key: 'third' }]

/**
 * The shape of a screen while it is read for the first time: a line where its sentence will be and a white card for each of its first parts, each with a
 * heading and a few lines. Every screen is drawn as these two things, so each draws the same placeholder, and the page does not jump when it is read.
 */
export function PlaceholderScreen() {
  return (
    <div className="dx-placeholder-screen" aria-hidden="true">
      <span className="dx-placeholder-line w-most" data-placeholder="sentence" />
      {PARTS.map((part) => (
        <div key={part.key} className="dx-placeholder-part" data-placeholder="part">
          <span className="dx-placeholder-line dx-placeholder-head" />
          <span className="dx-placeholder-line w-full" />
          <span className="dx-placeholder-line w-most" />
          <span className="dx-placeholder-line w-half" />
        </div>
      ))}
    </div>
  )
}
