import Icon from '../Icon';

export default function HoursDelivery({ info, onAskStaff }) {
  const groups = info?.hours_summary || [];
  const todayKey = info?.today?.key;
  const facts = (info?.delivery_info || '').split('\n').map((l) => l.trim()).filter(Boolean);

  return (
    <div id="hours-delivery" className="rounded-lg bg-light-surface-container-lowest border border-light-outline-variant p-gutter-lg grid grid-cols-1 sm:grid-cols-2 gap-gutter-lg">
      <div className="flex flex-col gap-gutter-sm">
        <h3 className="font-title text-title-lg text-light-on-surface flex items-center gap-2">
          <Icon name="schedule" className="text-light-primary" />
          <span>Opening Hours</span>
        </h3>
        <ul className="flex flex-col gap-1.5 font-body text-body-sm text-light-on-surface-variant">
          {groups.map((g) => (
            <li key={g.label} className={`flex justify-between gap-2 ${g.days.includes(todayKey) ? 'font-semibold text-light-primary' : ''}`}>
              <span>{g.label}</span>
              <span className={`tabular-nums ${g.days.includes(todayKey) ? '' : 'text-light-on-surface'}`}>{g.hours}</span>
            </li>
          ))}
        </ul>
      </div>

      <div className="flex flex-col gap-gutter-sm">
        <h3 className="font-title text-title-lg text-light-on-surface flex items-center gap-2">
          <Icon name="local_shipping" className="text-light-primary" />
          <span>Delivery FAQs</span>
        </h3>
        <ul className="flex flex-col gap-1.5 font-body text-body-sm text-light-on-surface-variant">
          {facts.map((line) => {
            const [label, ...rest] = line.split(':');
            return rest.length ? (
              <li key={line}><strong className="text-light-on-surface">{label}:</strong> {rest.join(':').trim()}</li>
            ) : (
              <li key={line}>{line}</li>
            );
          })}
          <li>
            <strong className="text-light-on-surface">Need Help?</strong>{' '}
            <button type="button" onClick={onAskStaff} className="text-light-primary underline font-label">Connect to Staff</button>
          </li>
        </ul>
      </div>
    </div>
  );
}
