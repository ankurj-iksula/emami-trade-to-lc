/** The time now. Every "today" in the app comes from here. */
export const clock = () => new Date();
/** Today as an ISO date, for example 2026-12-18. */
export const todayIso = () => { const d = clock(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
