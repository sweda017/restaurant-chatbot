import Icon from '../Icon';

export default function Header({ config, cartCount, onOpenCart }) {
  const nav = [
    ['#menu', 'Menu'],
    ['#reservations', 'Reservations'],
    ['#track-order', 'Track Order'],
    ['#hours-delivery', 'Hours & Delivery'],
  ];
  return (
    <header className="sticky top-0 z-30 bg-light-surface border-b border-light-outline-variant">
      <div className="max-w-7xl mx-auto px-gutter-md sm:px-gutter-lg py-gutter-md flex items-center justify-between gap-gutter-md">
        <a href="#top" className="flex items-center gap-gutter-sm">
          <span className="w-10 h-10 rounded-md bg-light-primary text-light-on-primary flex items-center justify-center">
            <Icon name="restaurant" className="text-title-lg" />
          </span>
          <div className="flex flex-col">
            <span className="font-headline text-title-lg text-light-on-surface leading-tight">{config.brandName}</span>
            <span className="font-body text-body-sm text-light-on-surface-variant">{config.tagline}</span>
          </div>
        </a>

        <nav className="hidden md:flex items-center gap-gutter-lg" aria-label="Primary navigation">
          {nav.map(([href, label]) => (
            <a key={href} href={href} className="font-label text-label-lg text-light-on-surface hover:text-light-primary transition-colors duration-state-change">
              {label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-gutter-sm">
          <button
            type="button"
            onClick={onOpenCart}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-2 rounded-md bg-light-surface-container-lowest text-light-primary border border-light-outline-variant font-label text-label-lg hover:bg-light-surface-container-low transition-colors duration-state-change"
          >
            <Icon name="shopping_bag" className="text-title-md" />
            <span>Order</span>
            <span className="px-2 py-0.5 rounded-full bg-light-primary text-light-on-primary font-mono text-label-sm tabular-nums">{cartCount}</span>
          </button>
          <a
            href="#reservations"
            className="hidden sm:inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-2 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change"
          >
            Reserve a Table
          </a>
        </div>
      </div>
    </header>
  );
}
