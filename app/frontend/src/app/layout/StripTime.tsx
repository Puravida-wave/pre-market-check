/** One thing the run strip says, with what it is: "Phase  agents". */
export function StripTime({ label, children }: { label: string; children: string }) {
  return <p className="dx-strip-cell"><span>{label}</span> <b>{children}</b></p>
}
