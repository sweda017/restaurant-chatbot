import { useEffect, useState } from 'react';
import { getMenu, mediaUrl } from '../../api/chatApi';
import { money } from '../../utils/format';
import Icon from '../Icon';

function DishCard({ item, onAdd }) {
  const img = mediaUrl(item.image);
  return (
    <article className="h-full rounded-lg bg-light-surface-container-lowest border border-light-outline-variant overflow-hidden flex flex-col">
      <div className="relative">
        {img ? (
          <img src={img} alt={item.name} className="w-full h-44 object-cover" loading="lazy" />
        ) : (
          <div className="w-full h-44 bg-light-surface-container flex items-center justify-center">
            <Icon name="restaurant" className="text-headline-md text-light-outline" />
          </div>
        )}
        <div className="absolute top-3 left-3 flex items-center gap-1.5">
          <span className={`px-2.5 py-1 rounded-full font-label text-label-sm ${item.is_veg ? 'bg-success-container text-on-success-container' : 'bg-light-error-container text-light-on-error-container'}`}>
            {item.is_veg ? 'Veg' : 'Non-Veg'}
          </span>
          {item.is_popular && (
            <span className="px-2.5 py-1 rounded-full bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm">Popular</span>
          )}
        </div>
      </div>
      <div className="p-gutter-md flex-1 flex flex-col gap-gutter-sm">
        <header className="flex flex-col gap-1">
          <h3 className="font-title text-title-lg text-light-on-surface">{item.name}</h3>
          <p className="font-body text-body-sm text-light-on-surface-variant">
            Spice: {item.spice_level} · Contains: {item.allergens.length ? item.allergens.join(', ') : 'No major allergens'}
          </p>
        </header>
        <p className="font-body text-body-md text-light-on-surface-variant flex-1">{item.description}</p>
        <footer className="flex items-center justify-between pt-3 border-t border-light-outline-variant mt-auto">
          <span className="font-mono text-title-md text-light-on-surface tabular-nums">{money(item.price)}</span>
          {item.is_available ? (
            <button
              type="button"
              onClick={() => onAdd(item)}
              className="inline-flex items-center gap-1.5 px-gutter-md py-2 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change"
            >
              <Icon name="add" className="text-title-md" />
              <span>Add</span>
            </button>
          ) : (
            <span className="px-3 py-1.5 rounded-md bg-light-surface-container-highest text-light-on-surface-variant font-label text-label-sm">Unavailable</span>
          )}
        </footer>
      </div>
    </article>
  );
}

export default function MenuSection({ config, diet, onDietChange, cart, onAdd, onOpenCart, onAskBot }) {
  const [category, setCategory] = useState('all');
  const [search, setSearch] = useState('');
  const [items, setItems] = useState([]);
  const [state, setState] = useState('loading'); // loading | ready | error
  const [attempt, setAttempt] = useState(0);

  // server-side filtering with a small debounce for the search box
  useEffect(() => {
    let cancelled = false;
    setState('loading');
    const timer = setTimeout(() => {
      const params = {};
      if (category !== 'all') params.category = category;
      if (diet === 'veg') params.veg = 'true';
      if (diet === 'non-veg') params.veg = 'false';
      if (search.trim()) params.q = search.trim();
      getMenu(params)
        .then((data) => !cancelled && (setItems(data), setState('ready')))
        .catch(() => !cancelled && setState('error'));
    }, search ? 250 : 0);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [category, diet, search, attempt]);

  const dietBtn = (value, label, icon) => (
    <button
      key={value}
      type="button"
      onClick={() => onDietChange(value)}
      className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-full font-label text-label-sm transition-colors duration-state-change ${
        diet === value
          ? 'bg-light-primary text-light-on-primary'
          : 'bg-light-surface-container-lowest text-light-on-surface border border-light-outline-variant hover:bg-light-surface-container'
      }`}
    >
      {icon && <Icon name={icon} className="text-body-md text-success" />}
      <span>{label}</span>
    </button>
  );

  return (
    <section id="menu" className="max-w-7xl mx-auto px-gutter-md sm:px-gutter-lg pb-section">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-gutter-md mb-gutter-lg">
        <div className="flex flex-col gap-gutter-xs">
          <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-light-on-surface">Menu &amp; Dietary Explorer</h2>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Filter by veg/non-veg, category, spice level, or allergens—or ask the Hues AI assistant to recommend a dish.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onAskBot('Show me popular recommendations')}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-light-surface-container-low text-light-on-surface border border-light-outline-variant font-label text-label-sm hover:bg-light-surface-container transition-colors duration-state-change"
        >
          <Icon name="auto_awesome" className="text-body-md text-light-primary" />
          <span>Ask AI for Recommendations</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-start">
        <aside className="lg:col-span-3 lg:sticky lg:top-24 rounded-lg bg-light-surface-container-low border border-light-outline-variant p-gutter-md flex flex-col gap-gutter-lg">
          <label className="flex flex-col gap-1.5">
            <span className="font-label text-label-sm text-light-on-surface">Search Menu</span>
            <div className="relative flex items-center">
              <Icon name="search" className="text-title-md text-light-on-surface-variant absolute left-3 pointer-events-none" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Dishes, allergens..."
                className="w-full pl-10 pr-3 py-2 rounded-md bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface font-body text-body-md placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
              />
            </div>
          </label>

          <div className="flex flex-col gap-gutter-sm">
            <span className="font-label text-label-sm text-light-on-surface">Dietary Preference</span>
            <div className="flex flex-wrap gap-2">
              {dietBtn('all', 'All')}
              {dietBtn('veg', 'Veg Only', 'eco')}
              {dietBtn('non-veg', 'Non-Veg')}
            </div>
          </div>

          <div className="flex flex-col gap-gutter-sm">
            <span className="font-label text-label-sm text-light-on-surface">Categories</span>
            <div className="flex flex-row lg:flex-col flex-wrap gap-1.5">
              {config.categories.map((c) => (
                <button
                  key={c.slug}
                  type="button"
                  onClick={() => setCategory(c.slug)}
                  className={`text-left px-3 py-2 rounded-md font-label text-label-lg transition-colors duration-state-change ${
                    category === c.slug
                      ? 'bg-light-surface-variant text-light-on-surface'
                      : 'text-light-on-surface-variant hover:bg-light-surface-container'
                  }`}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          <div className="p-gutter-md rounded-md bg-light-surface-container-lowest border border-light-outline-variant flex flex-col gap-gutter-sm">
            <div className="flex items-center justify-between">
              <span className="font-title text-title-md text-light-on-surface">Your Order</span>
              <span className="font-mono text-mono-md text-light-primary tabular-nums">{money(cart.total)}</span>
            </div>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              {cart.count ? `${cart.count} item${cart.count > 1 ? 's' : ''} ready for pickup or delivery` : 'Your order is empty'}
            </p>
            <button
              type="button"
              onClick={onOpenCart}
              className="w-full py-2 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change"
            >
              Review &amp; Place Order
            </button>
          </div>
        </aside>

        <div className="lg:col-span-9 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-lg items-stretch">
          {state === 'error' && (
            <div className="col-span-full rounded-lg bg-light-error-container text-light-on-error-container p-gutter-lg text-center font-body text-body-md">
              <p>Couldn't load the menu. Please check that the backend server is running, then try again.</p>
              <button type="button" onClick={() => setAttempt((n) => n + 1)} className="mt-3 px-4 py-2 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg">Try again</button>
            </div>
          )}
          {state === 'ready' && items.length === 0 && (
            <div className="col-span-full rounded-lg bg-light-surface-container-low border border-light-outline-variant p-gutter-xl text-center flex flex-col items-center gap-2">
              <span className="font-title text-title-lg text-light-on-surface">No matching dishes found</span>
              <span className="font-body text-body-md text-light-on-surface-variant">Try clearing your search or switching dietary filters.</span>
            </div>
          )}
          {state === 'loading' && items.length === 0 && (
            <div className="col-span-full p-gutter-xl text-center font-body text-body-md text-light-on-surface-variant">Loading menu…</div>
          )}
          {items.map((item) => (
            <DishCard key={item.id} item={item} onAdd={onAdd} />
          ))}
        </div>
      </div>
    </section>
  );
}
