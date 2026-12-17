// Purpose: join class names conditionally; later Tailwind classes win over earlier ones
// (so a caller's "w-28" replaces a control's default "w-full").
import clsx, { type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
export const cn = (...v: ClassValue[]) => twMerge(clsx(v));
