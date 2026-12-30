import { money } from '../../utils/format';
import Icon from '../Icon';

// shown only if the photo itself cannot be loaded
const FALLBACK_IMG = 'data:image/svg+xml;utf8,' + encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="640" viewBox="0 0 900 640">' +
  '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#B8432F"/><stop offset="1" stop-color="#FEA047"/></linearGradient></defs>' +
  '<rect width="900" height="640" fill="url(#g)"/>' +
  '<circle cx="450" cy="320" r="150" fill="none" stroke="#FFE6E1" stroke-width="10" opacity=".8"/>' +
  '<circle cx="450" cy="320" r="105" fill="none" stroke="#FFE6E1" stroke-width="4" opacity=".6"/>' +
  '<text x="450" y="342" font-family="Georgia,serif" font-size="64" text-anchor="middle" fill="#FFFFFF">Hues</text></svg>');

export default function Hero({ config, info, featured, onAdd, onOpenChat }) {
  const today = info?.today;
  return (
    <section className="max-w-7xl mx-auto px-gutter-md sm:px-gutter-lg pt-gutter-lg pb-section">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-center">
        <div className="lg:col-span-6 flex flex-col gap-gutter-lg">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            {today && (
              <div className="inline-flex items-center gap-gutter-sm px-3 py-1.5 rounded-full bg-success-container text-on-success-container">
                <Icon name="schedule" className="text-body-md" />
                <span className="font-label text-label-sm">
                  {today.hours === 'Closed' ? 'Closed Today' : `Open Today · ${today.hours}`}
                </span>
              </div>
            )}
            <div className="inline-flex items-center gap-gutter-sm px-3 py-1.5 rounded-full bg-light-surface-container text-light-on-surface">
              <Icon name="location_on" className="text-body-md text-light-primary" />
              <span className="font-label text-label-sm">{config.locationLabel}</span>
            </div>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-light-on-surface text-balance">
            Vibrant Wood-Fired Flavors, Crafted Fresh
          </h1>
          <p className="font-body text-body-lg text-light-on-surface-variant max-w-prose text-pretty">
            Welcome to Hues Restaurant. Explore seasonal curries, charred flatbreads, and craft mocktails—or ask our AI Concierge in the
            bottom-right corner to filter veg dishes, reserve a table, place an order, or track delivery.
          </p>

          <div className="flex flex-wrap items-center gap-gutter-md">
            <a href="#menu" className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change">
              Explore Menu
            </a>
            <button
              type="button"
              onClick={onOpenChat}
              className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-md bg-light-surface-container-lowest text-light-primary border border-light-outline-variant font-label text-label-lg hover:bg-light-surface-container-low transition-colors duration-state-change"
            >
              <Icon name="smart_toy" className="text-title-md" />
              <span>Chat with Hues AI</span>
            </button>
          </div>

          <div className="grid grid-cols-3 gap-gutter-md pt-gutter-md border-t border-light-outline-variant">
            {[
              ['18+', 'Veg & Non-Veg Plates'],
              ['25 min', 'Avg. Pickup & Delivery'],
              ['4.9 ★', 'Guest Dining Rating'],
            ].map(([value, label]) => (
              <div key={label} className="flex flex-col gap-0.5">
                <span className="font-headline text-headline-md text-light-on-surface tabular-nums">{value}</span>
                <span className="font-body text-body-sm text-light-on-surface-variant">{label}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-6">
          <div className="relative rounded-xl overflow-hidden border border-light-outline-variant bg-light-surface-container-low">
            <img
              src={config.heroImage}
              onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = FALLBACK_IMG; }}
              alt="Artisanal dishes and wood-fired flatbreads served on a warm table at Hues Restaurant"
              className="w-full h-72 sm:h-96 lg:h-[440px] object-cover"
            />
            {featured && (
              <div className="p-gutter-md bg-light-surface-container-lowest border-t border-light-outline-variant flex flex-wrap items-center justify-between gap-gutter-sm">
                <div className="flex items-center gap-gutter-sm">
                  <span className="px-2.5 py-1 rounded-full bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm">Popular Tonight</span>
                  <span className="font-title text-title-md text-light-on-surface">{featured.name}</span>
                </div>
                <button
                  type="button"
                  onClick={() => onAdd(featured)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary font-label text-label-sm hover:bg-light-primary-container transition-colors duration-state-change"
                >
                  <Icon name="add" className="text-body-md" />
                  <span>Add · {money(featured.price)}</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
