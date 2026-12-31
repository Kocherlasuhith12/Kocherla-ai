import { createContext } from 'react'
import type { GlassLevel } from './glass'

/** The look chosen in Settings. */
export const LookContext = createContext<GlassLevel>('solid')
