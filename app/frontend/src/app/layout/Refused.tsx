/** What the server said when it refused a poll. It is the server's own sentence, and it is not a lost server. */
export function Refused({ sentence }: { sentence: string }) {
  return <p className="dx-refused" role="alert">The server refused to answer: {sentence}</p>
}
