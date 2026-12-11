interface PageButtonsProps {
  /** How many rows a page holds: the buttons say it, "Next 25". */
  size: number
  /** There is a page before this one: back to the first. */
  earlier: boolean
  /** There is a page after this one, and it holds rows. */
  later: boolean
  onFirst: () => void
  onNext: () => void
}

/** The two buttons that turn the pages of a table: **First 25** from a later page, **Next 25** while there is one. Nothing when the table is one page. */
export function PageButtons({ size, earlier, later, onFirst, onNext }: PageButtonsProps) {
  if (!earlier && !later) return null
  return (
    <p className="dx-pager">
      {earlier && <button type="button" className="dx-pager-btn" onClick={onFirst}>First {size}</button>}
      {later && <button type="button" className="dx-pager-btn" onClick={onNext}>Next {size}</button>}
    </p>
  )
}
