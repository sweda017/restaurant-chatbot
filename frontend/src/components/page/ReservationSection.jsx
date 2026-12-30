import { useState } from 'react';
import { createBooking, errorMessage } from '../../api/chatApi';
import { isoDateFromToday, prettyDate } from '../../utils/format';

const field = 'w-full px-3.5 py-2.5 rounded-md bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface font-body text-body-md focus:border-light-primary focus:ring-1 focus:ring-light-primary';

export default function ReservationSection({ config, onBooked }) {
  const [form, setForm] = useState({
    name: '', phone: '', date: isoDateFromToday(1), time: '7:30 PM', guests: 4, special_request: '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const booking = await createBooking({ ...form, guests: Number(form.guests) });
      setResult(booking);
      onBooked?.(booking);
    } catch (err) {
      setResult(null);
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="lg:col-span-6 rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg flex flex-col gap-gutter-lg">
      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-light-on-surface">Reserve a Table</h2>
        <p className="font-body text-body-md text-light-on-surface-variant">
          Instant capacity check and booking reference code—or book conversationally in the Hues AI Chatbot.
        </p>
      </div>

      <form onSubmit={submit} className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Guest Name</span>
          <input required value={form.name} onChange={set('name')} placeholder="e.g. Priya Raman" className={field} />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Phone Number</span>
          <input required type="tel" value={form.phone} onChange={set('phone')} placeholder="98765 43210" className={field} />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Date</span>
          <input required type="date" min={isoDateFromToday(0)} value={form.date} onChange={set('date')} className={field} />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Time</span>
          <select value={form.time} onChange={set('time')} className={field}>
            {config.reservationTimes.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Guests</span>
          <select value={form.guests} onChange={set('guests')} className={field}>
            {config.reservationGuests.map((g) => <option key={g} value={g}>{g} Guests</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="font-label text-label-sm text-light-on-surface">Special Request</span>
          <input value={form.special_request} onChange={set('special_request')} maxLength={300} placeholder="Window booth, allergy note..." className={field} />
        </label>

        <div className="sm:col-span-2 flex flex-wrap items-center justify-between gap-gutter-md pt-2">
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container disabled:opacity-60 transition-colors duration-state-change"
          >
            {busy ? 'Checking availability…' : 'Confirm Table Reservation'}
          </button>
          <span className="font-body text-body-sm text-light-on-surface-variant">Instant confirmation · No deposit needed</span>
        </div>
      </form>

      {error && (
        <div role="alert" className="rounded-md bg-light-error-container text-light-on-error-container p-gutter-md font-body text-body-md">{error}</div>
      )}
      {result && (
        <div className="rounded-md bg-success-container text-on-success-container p-gutter-md flex items-start justify-between gap-gutter-md">
          <div className="flex flex-col gap-1">
            <span className="font-title text-title-md">Reservation Confirmed</span>
            <span className="font-body text-body-md">
              {result.name} · {prettyDate(result.date)} at {result.time} · {result.guests} Guests
            </span>
          </div>
          <span className="font-mono text-mono-md px-2.5 py-1 rounded-md bg-light-surface-container-lowest text-light-on-surface">{result.reference_code}</span>
        </div>
      )}
    </div>
  );
}
