import { rapove } from '../../instagram/scripts/channels.ts'
import { createArchive } from '../../instagram/scripts/archive.ts'

export const { source, prepare, publish, run } = createArchive(rapove)
if (import.meta.main) await run()
