// The product's mark: the sun of the Uruguayan flag rising over the Río de la Plata.
// Decorative: the product name is always written next to it.
export default function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
      <rect className="brand-mark-sky" width="32" height="32" rx="9" />
      <path className="brand-mark-sun" d="M10.5 18.5a5.5 5.5 0 0 1 11 0Z" />
      <path className="brand-mark-rays" d="M16 10.2V7.4M10.1 12.6 8.1 10.6M21.9 12.6l2-2" />
      <path className="brand-mark-river" d="M6 22.6q2.5-2.2 5 0t5 0 5 0 5 0" />
    </svg>
  );
}
