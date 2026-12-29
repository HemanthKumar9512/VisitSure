// A small set of line icons, so no icon package is needed.
const PATHS = {
  check: 'M5 12.5l4.5 4.5L19 7.5',
  alert: 'M12 4L2.8 19.5h18.4L12 4zM12 10v4.5M12 17v.2',
  person: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4.5 20.5c.8-3.6 3.800-5.500 7.500-5.500s6.700 1.900 7.500 5.500',
  phone: 'M6 3.500h3l1.700 4.500-2.200 1.600a12 12 0 005.900 5.900l1.600-2.200 4.500 1.700v3a2 2 0 01-2.200 2A16.500 16.500 0 014 5.700a2 2 0 012-2.200z',
  mic: 'M12 3.500a3 3 0 00-3 3v5a3 3 0 006 0v-5a3 3 0 00-3-3zM5.500 11.500a6.500 6.500 0 0013 0M12 18v3',
  stop: 'M7 7h10v10H7z',
  clock: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7.500V12l3 2',
  shield: 'M12 3l7.500 3v5.500c0 4.700-3.100 8.200-7.500 9.500-4.400-1.300-7.500-4.800-7.500-9.500V6L12 3zM8.800 12l2.300 2.300 4.200-4.400',
  reset: 'M4.500 12a7.500 7.500 0 107.500-7.500c-2.600 0-4.700 1.200-6.200 3M5 3.500v4.300h4.300',
  play: 'M7.500 4.500l11.500 7.500-11.500 7.500z',
  list: 'M9 6.500h11M9 12h11M9 17.500h11M4.500 6.500h.2M4.500 12h.2M4.500 17.500h.2',
  send: 'M4 12l16-7.500-5.500 15.500-3-6L4 12zM11.500 14L20 4.500',
  sound: 'M4 9.500v5h3.500L12 18.500v-13L7.500 9.500H4zM15.500 9a4 4 0 010 6M18 6.500a7.500 7.500 0 010 11',
  calendar: 'M4.500 6.500h15v13h-15zM4.500 10.500h15M8.500 4v4M15.500 4v4',
  plus: 'M12 5v14M5 12h14',
  close: 'M6 6l12 12M18 6L6 18',
}
export type IconName = keyof typeof PATHS

export function Icon({ name, className = 'size-5' }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={`shrink-0 ${className}`} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[name]} />
    </svg>
  )
}
