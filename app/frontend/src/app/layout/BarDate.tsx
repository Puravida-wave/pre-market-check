import { longDate } from '@shared/lib/format'
import { useState } from 'react'
import { useMeta, useOpenDay } from '../../api/meta'
import { DaysTable } from '../../components/DaysTable'
import { DetailPanel } from '../../components/DetailPanel'

/**
 * The day that is open, as one button: its name, and with it the date of the day as the desk lists it, its trading date in words. A day with no date has
 * its name alone. The button opens the days in the panel on the right, the same list Settings shows: a click on a day opens it and closes the panel.
 * It is a button and a panel, not a dropdown: no arrow says otherwise. When the desk could not be read, the bar says so in the server's sentence.
 */
export function BarDate() {
  const meta = useMeta()
  const day = useOpenDay()
  const [open, setOpen] = useState(false)
  if (meta.data === undefined) return meta.isError ? <p className="dx-date">The desk could not be read: {meta.error.message}</p> : null
  const tradingDate = meta.data.days.find((one) => one.name === day)?.trading_date ?? null
  const date = tradingDate === null ? null : longDate(tradingDate)
  const opens = `${day} is the day shown. Open the days`
  return (
    <div className="dx-bar-day">
      <button type="button" className="dx-day" aria-label={date === null ? opens : `${opens}. ${date}`} onClick={() => setOpen(true)}>
        <span>{day}</span>
        {date !== null && <>{' '}<span className="dx-date">{date}</span></>}
      </button>
      <DetailPanel open={open} title="Open a day" onClose={() => setOpen(false)}>
        <DaysTable inPanel onPicked={() => setOpen(false)} />
      </DetailPanel>
    </div>
  )
}
