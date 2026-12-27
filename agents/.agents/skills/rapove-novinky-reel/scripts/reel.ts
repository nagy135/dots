import { rapove } from '../../instagram/scripts/channels.ts'
import { createReels } from '../../instagram/scripts/reel.ts'

export const { next, prepare, publish, run } = createReels(rapove)
if (import.meta.main) await run()
