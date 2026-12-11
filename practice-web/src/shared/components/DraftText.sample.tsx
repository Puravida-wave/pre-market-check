import { DraftText } from './DraftText'

/** Copy this: a draft to read as written, with a button for the file as it is. The text goes in as a string and cannot run as code. */
export function DraftTextSample() {
  return <DraftText label="The draft to the owner" text={'# To AOMC\n\nThe **borrow** check is not ready.\n\n- Item 3 needs a look'} />
}
