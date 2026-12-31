import type { TaskState } from '../lib/home'

/** The circle of a task: dashed (to do), half drawn (in progress), or filled with a tick (done). */
export function TaskMark({ state, size = 22 }: { state: TaskState; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden>
      {state === 'done' ? (
        <>
          <circle cx="12" cy="12" r="10" className="fill-fg" />
          <path d="M7.5 12.5l3 3 6-6.5" className="stroke-canvas" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </>
      ) : state === 'doing' ? (
        <>
          <circle cx="12" cy="12" r="9.5" className="stroke-track" strokeWidth="2" />
          <path d="M12 2.5a9.5 9.5 0 0 1 0 19" className="stroke-fg" strokeWidth="2" strokeLinecap="round" />
        </>
      ) : (
        <circle cx="12" cy="12" r="9.5" className="stroke-subtle" strokeWidth="2" strokeDasharray="3 3" />
      )}
    </svg>
  )
}
