import { Modal } from '../../components/Modal'
import { ToolForm, type ToolFormProps } from './ToolForm'

/**
 * The dialog that starts a tool of the run: what it does, the name it runs under, one main button and Cancel. Escape closes it, and the keyboard
 * stays inside while it is open. The name goes on the record of who started the tool; the form says before it is sent whether the desk has saved it,
 * and the server refuses a name nobody saved, in its own words.
 */
export function ToolDialog({ open, title, ...form }: ToolFormProps & { open: boolean; title: string }) {
  return (
    <Modal open={open} onClose={form.onClose} title={title}>
      {open && <ToolForm {...form} />}
    </Modal>
  )
}
