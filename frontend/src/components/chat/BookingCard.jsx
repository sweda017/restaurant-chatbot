import { prettyDate } from '../../utils/format';

export default function BookingCard({ booking }) {
  const cancelled = booking.status === 'cancelled';
  return (
    <div className="flex-1 rounded-lg bg-light-surface-container-low border border-light-outline-variant p-3 flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="font-title text-body-md font-semibold text-light-on-surface">Table Reservation</span>
        <span
          className={`px-2 py-0.5 rounded-full font-label text-label-sm capitalize ${
            cancelled ? 'bg-light-error-container text-light-on-error-container' : 'bg-success-container text-on-success-container'
          }`}
        >
          {booking.status}
        </span>
      </div>
      <p className="font-body text-body-sm text-light-on-surface-variant">
        {prettyDate(booking.date)} · {booking.time} · {booking.guests} Guests
      </p>
      <span className="font-mono text-label-sm text-light-primary">Ref: {booking.reference_code}</span>
    </div>
  );
}
