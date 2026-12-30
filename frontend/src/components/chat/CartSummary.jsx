import { money } from '../../utils/format';

/** Draft order ("order_draft") or placed order ("order") summary inside the chat. */
export default function CartSummary({ card }) {
  const isOrder = card.type === 'order';
  return (
    <div className="flex-1 rounded-lg bg-light-surface-container-low border border-light-outline-variant p-3 flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="font-title text-body-md font-semibold text-light-on-surface">
          {isOrder ? `Order ${card.reference_code}` : 'Your order so far'}
        </span>
        {isOrder && (
          <span className="px-2 py-0.5 rounded-full bg-light-tertiary-container text-light-on-tertiary-container font-label text-label-sm">
            {card.status_label}
          </span>
        )}
      </div>
      <ul className="flex flex-col gap-0.5 font-body text-body-sm text-light-on-surface-variant">
        {card.items.map((i) => (
          <li key={i.name} className="flex justify-between gap-2">
            <span>{i.qty} × {i.name}</span>
            <span className="font-mono tabular-nums">{money(i.unit_price * i.qty)}</span>
          </li>
        ))}
      </ul>
      <div className="flex justify-between pt-1.5 border-t border-light-outline-variant">
        <span className="font-label text-label-sm text-light-on-surface">Total</span>
        <span className="font-mono text-mono-md text-light-primary tabular-nums">{money(card.total)}</span>
      </div>
      {isOrder && (
        <span className="font-body text-body-sm text-light-on-surface-variant capitalize">
          {card.order_type}
          {card.eta_minutes ? ` · Est. ${card.eta_minutes} mins` : ''}
        </span>
      )}
    </div>
  );
}
