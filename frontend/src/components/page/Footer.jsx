export default function Footer({ config, info }) {
  return (
    <footer className="bg-light-surface-container-low border-t border-light-outline-variant py-gutter-lg">
      <div className="max-w-7xl mx-auto px-gutter-md sm:px-gutter-lg flex flex-col sm:flex-row items-center justify-between gap-gutter-md">
        <div className="flex items-center gap-gutter-sm">
          <span className="font-headline text-title-md text-light-on-surface">{info?.name || config.brandName}</span>
          {info?.address && (
            <span className="font-body text-body-sm text-light-on-surface-variant">· {info.address}{info.phone ? ` · ${info.phone}` : ''}</span>
          )}
        </div>
        <p className="font-body text-body-sm text-light-on-surface-variant text-balance">Powered by Hues AI Concierge · Veg, Allergen &amp; Live Order Aware</p>
      </div>
    </footer>
  );
}
