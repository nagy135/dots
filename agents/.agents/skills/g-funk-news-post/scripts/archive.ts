import { gFunk } from '../../instagram/scripts/channels.ts'
import { createArchive } from '../../instagram/scripts/archive.ts'

export const { source, prepare, publish, run } = createArchive(gFunk)
if (import.meta.main) await run()
