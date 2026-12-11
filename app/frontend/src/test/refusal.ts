/** What the fake server answers when it refuses: its status, and its sentence in the shape of every refusal (`{"error": {"code", "message"}}`). */
export const refusal = (status: number, message: string) => ({ status, json: { error: { code: 'refused', message } } })
