import { gFunk } from '../../instagram/scripts/channels.ts'
import { createReels } from '../../instagram/scripts/reel.ts'

export const { next, prepare, publish, run } = createReels(gFunk)
if (import.meta.main) await run()
