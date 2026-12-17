// Purpose: the product mark in the sidebar. Replace the square and the two text lines with
// Emami's logo file when the brand guidelines arrive; the size slot stays 32 x 32.
import { Link } from 'react-router';

export function BrandMark() {
  return (
    <Link to="/" className="flex items-center gap-3 rounded-md outline-offset-4" aria-label="Trade to LC, home">
      <span className="grid size-8 place-items-center rounded-md bg-brand-600 text-sm font-semibold text-white" aria-hidden="true">E</span>
      <span className="leading-tight">
        <span className="block text-base font-semibold text-white">Trade to LC</span>
        <span className="block text-xs text-nav-muted">Emami Agrotech Ltd</span>
      </span>
    </Link>
  );
}
