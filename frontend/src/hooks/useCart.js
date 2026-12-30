import { useCallback, useMemo, useState } from 'react';

/** Page cart: [{ item, qty }] keeping a snapshot of the menu item (name, price, image). */
export default function useCart() {
  const [lines, setLines] = useState([]);

  const add = useCallback((item, qty = 1) => {
    setLines((prev) => {
      const found = prev.find((l) => l.item.id === item.id);
      if (found) return prev.map((l) => (l.item.id === item.id ? { ...l, qty: Math.min(l.qty + qty, 20) } : l));
      return [...prev, { item, qty }];
    });
  }, []);

  const change = useCallback((id, delta) => {
    setLines((prev) =>
      prev.map((l) => (l.item.id === id ? { ...l, qty: l.qty + delta } : l)).filter((l) => l.qty > 0 && l.qty <= 20),
    );
  }, []);

  const clear = useCallback(() => setLines([]), []);

  const count = useMemo(() => lines.reduce((s, l) => s + l.qty, 0), [lines]);
  const total = useMemo(() => lines.reduce((s, l) => s + l.item.price * l.qty, 0), [lines]);

  return { lines, count, total, add, change, clear };
}
