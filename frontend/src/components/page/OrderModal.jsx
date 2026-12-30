import { useState } from 'react';
import { createOrder, errorMessage } from '../../api/chatApi';
import { money } from '../../utils/format';
import Icon from '../Icon';

const field = 'w-full px-3 py-2 rounded-md bg-light-surface-container-lowest border border-light-outline-variant font-body text-body-md text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary';

export default function OrderModal({ open, cart, onClose, onPlaced }) {
  const [orderType, setOrderType] = useState('delivery');
  const [form, setForm] = useState({ name: '', phone: '', address: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!open) return null;

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const tab = (type, label) => (
    <button
      type="button"
      onClick={() => setOrderType(type)}
      className={`flex-1 py-1.5 rounded-sm font-label text-label-sm ${
        orderType === type ? 'bg-light-surface-container-lowest text-light-on-surface shadow-sm' : 'text-light-on-surface-variant'
      }`}
    >
      {label}
    </button>
  );

  const place = async () => {
    setBusy(true);
    setError('');
    try {
      const order = await createOrder({
        items: cart.lines.map((l) => ({ menu_item_id: l.item.id, quantity: l.qty })),
        order_type: orderType,
        delivery_address: form.address,
        name: form.name,
        phone: form.phone,
      });
      cart.clear();
      onPlaced(order);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-light-on-surface/40 flex items-center justify-center p-gutter-md" role="dialog" aria-modal="true" aria-label="Your Hues order">
      <div className="w-full max-w-md max-h-full overflow-y-auto rounded-xl bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg chatbot-shadow flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between">
          <h3 className="font-headline text-headline-md text-light-on-surface">Your Hues Order</h3>
          <button type="button" onClick={onClose} aria-label="Close order summary" className="w-9 h-9 rounded-full bg-light-surface-container flex items-center justify-center text-light-on-surface hover:bg-light-surface-container-high">
            <Icon name="close" className="text-title-md" />
          </button>
        </div>

        <div className="flex gap-2 p-1 rounded-md bg-light-surface-container">
          {tab('delivery', 'Delivery')}
          {tab('pickup', 'Pickup')}
        </div>

        <div className="flex flex-col gap-gutter-sm max-h-56 overflow-y-auto">
          {cart.lines.length === 0 ? (
            <p className="font-body text-body-md text-light-on-surface-variant py-4 text-center">No dishes added yet.</p>
          ) : (
            cart.lines.map(({ item, qty }) => (
              <div key={item.id} className="flex items-center justify-between gap-2 p-2.5 rounded-md bg-light-surface-container-low">
                <div className="flex flex-col min-w-0">
                  <span className="font-title text-body-md font-semibold text-light-on-surface truncate">{item.name}</span>
                  <span className="font-mono text-body-sm text-light-on-surface-variant tabular-nums">{qty} × {money(item.price)}</span>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button type="button" aria-label={`Remove one ${item.name}`} onClick={() => cart.change(item.id, -1)} className="w-7 h-7 rounded-full bg-light-surface-container-lowest border border-light-outline-variant flex items-center justify-center">
                    <Icon name="remove" className="text-body-md" />
                  </button>
                  <button type="button" aria-label={`Add one ${item.name}`} onClick={() => cart.change(item.id, 1)} className="w-7 h-7 rounded-full bg-light-surface-container-lowest border border-light-outline-variant flex items-center justify-center">
                    <Icon name="add" className="text-body-md" />
                  </button>
                  <span className="font-mono text-mono-md text-light-on-surface tabular-nums w-16 text-right">{money(item.price * qty)}</span>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="grid grid-cols-2 gap-gutter-sm">
          <label className="flex flex-col gap-1">
            <span className="font-label text-label-sm text-light-on-surface">Your Name</span>
            <input value={form.name} onChange={set('name')} placeholder="Priya Raman" className={field} />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-label-sm text-light-on-surface">Phone</span>
            <input type="tel" value={form.phone} onChange={set('phone')} placeholder="98765 43210" className={field} />
          </label>
        </div>
        {orderType === 'delivery' && (
          <label className="flex flex-col gap-1">
            <span className="font-label text-label-sm text-light-on-surface">Delivery Address</span>
            <input value={form.address} onChange={set('address')} placeholder="12, 3rd Main Road, Anna Nagar, Chennai" className={field} />
          </label>
        )}

        {error && <div role="alert" className="rounded-md bg-light-error-container text-light-on-error-container p-3 font-body text-body-sm">{error}</div>}

        <div className="flex items-center justify-between pt-2 border-t border-light-outline-variant">
          <span className="font-title text-title-md text-light-on-surface">Total</span>
          <span className="font-mono text-title-lg text-light-primary tabular-nums">{money(cart.total)}</span>
        </div>

        <button
          type="button"
          disabled={busy || cart.lines.length === 0}
          onClick={place}
          className="w-full py-3 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container disabled:opacity-60 transition-colors duration-state-change"
        >
          {busy ? 'Placing order…' : 'Place Order'}
        </button>
      </div>
    </div>
  );
}
