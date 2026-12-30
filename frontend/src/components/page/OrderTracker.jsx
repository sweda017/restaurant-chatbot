import { useEffect, useState } from 'react';
import { errorMessage, getOrder } from '../../api/chatApi';
import Icon from '../Icon';

const ICONS = { placed: 'receipt_long', preparing: 'skillet', out_for_delivery: 'delivery_dining', delivered: 'task_alt', cancelled: 'cancel' };

export default function OrderTracker({ externalCode }) {
  const [code, setCode] = useState(externalCode);
  const [order, setOrder] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const lookup = async (c) => {
    const value = (c || '').trim().toUpperCase();
    if (!value) return;
    setBusy(true);
    setError('');
    try {
      setOrder(await getOrder(value));
    } catch (err) {
      setOrder(null);
      setError(err?.response?.status === 404 ? 'We could not find that order. Check the code and try again.' : errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  // when the page places a new order (or the demo code changes), show it straight away
  useEffect(() => {
    setCode(externalCode);
    lookup(externalCode);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalCode]);

  return (
    <div className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg flex flex-col gap-gutter-md">
      <div className="flex items-center justify-between gap-gutter-sm">
        <div>
          <h2 className="font-headline text-headline-md text-light-on-surface">Track Your Order</h2>
          <p className="font-body text-body-sm text-light-on-surface-variant">
            Enter your reference code (try <span className="font-mono text-light-on-surface">ORD-4912</span>).
          </p>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-light-tertiary-container text-light-on-tertiary-container font-label text-label-sm">Live Status</span>
      </div>

      <form onSubmit={(e) => { e.preventDefault(); lookup(code); }} className="flex flex-wrap sm:flex-nowrap items-center gap-gutter-sm">
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder="e.g. ORD-4912"
          aria-label="Order reference code"
          className="flex-1 min-w-0 px-3.5 py-2.5 rounded-md bg-light-surface-container-lowest border border-light-outline-variant font-mono text-mono-md text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
        />
        <button type="submit" disabled={busy} className="px-gutter-lg py-2.5 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container disabled:opacity-60 transition-colors duration-state-change">
          {busy ? 'Checking…' : 'Track Order'}
        </button>
      </form>

      {error && <div role="alert" className="p-gutter-md rounded-md bg-light-error-container text-light-on-error-container font-body text-body-md">{error}</div>}
      {order && (
        <div className="p-gutter-md rounded-md bg-light-surface-container-low border border-light-outline-variant flex items-center gap-gutter-md">
          <span className="w-10 h-10 rounded-full bg-light-tertiary-container text-light-on-tertiary-container flex items-center justify-center shrink-0">
            <Icon name={ICONS[order.status] || 'receipt_long'} className="text-title-md" />
          </span>
          <div className="flex flex-col min-w-0">
            <span className="font-title text-title-md text-light-on-surface">{order.status_label} · {order.reference_code}</span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              {order.items.map((i) => `${i.name} ×${i.qty}`).join(', ')}
              {order.eta_minutes ? ` · Est. ${order.eta_minutes} mins` : ''}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
