import { mediaUrl } from '../../api/chatApi';
import { money } from '../../utils/format';
import Icon from '../Icon';

export default function MenuCard({ item, onAdd }) {
  const img = mediaUrl(item.image);
  return (
    <div className="flex-1 rounded-lg bg-light-surface-container-lowest border border-light-outline-variant overflow-hidden">
      <div className="flex items-center gap-3 p-2.5">
        {img ? (
          <img src={img} alt={item.name} className="w-16 h-16 rounded-md object-cover shrink-0" />
        ) : (
          <span className="w-16 h-16 rounded-md bg-light-surface-container flex items-center justify-center shrink-0">
            <Icon name="restaurant" className="text-title-lg text-light-outline" />
          </span>
        )}
        <div className="flex-1 min-w-0 flex flex-col gap-1">
          <div className="flex items-center justify-between gap-2">
            <span className="font-title text-body-md font-semibold text-light-on-surface truncate">{item.name}</span>
            <span
              className={`px-2 py-0.5 rounded-full font-label text-label-sm shrink-0 ${
                item.is_veg ? 'bg-success-container text-on-success-container' : 'bg-light-error-container text-light-on-error-container'
              }`}
            >
              {item.is_veg ? 'Veg' : 'Non-Veg'}
            </span>
          </div>
          <span className="font-body text-body-sm text-light-on-surface-variant">
            {item.spice_level} Spice{item.allergens?.length ? ` · ${item.allergens.join(', ')}` : ''}
          </span>
          <div className="flex items-center justify-between pt-1">
            <span className="font-mono text-mono-md text-light-on-surface tabular-nums">{money(item.price)}</span>
            {item.is_available ? (
              <button
                type="button"
                onClick={() => onAdd?.(item)}
                className="px-2.5 py-1 rounded-md bg-light-primary text-light-on-primary font-label text-label-sm hover:bg-light-primary-container transition-colors"
              >
                Add
              </button>
            ) : (
              <span className="px-2.5 py-1 rounded-md bg-light-surface-container-highest text-light-on-surface-variant font-label text-label-sm">
                Unavailable
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
