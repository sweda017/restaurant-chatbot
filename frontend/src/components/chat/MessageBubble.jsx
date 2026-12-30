import Icon from '../Icon';
import RichText from '../RichText';
import BookingCard from './BookingCard';
import CartSummary from './CartSummary';
import MenuCard from './MenuCard';

function Card({ card, onAddItem }) {
  switch (card.type) {
    case 'menu_item':
      return <MenuCard item={card} onAdd={onAddItem} />;
    case 'booking':
      return <BookingCard booking={card} />;
    case 'order':
    case 'order_draft':
      return <CartSummary card={card} />;
    case 'handoff':
      return (
        <div className="flex-1 rounded-lg bg-light-tertiary-container text-light-on-tertiary-container p-3 font-body text-body-sm">
          Staff notified · Ref <span className="font-mono">{card.reference}</span>
        </div>
      );
    default:
      return null;
  }
}

export default function MessageBubble({ message, onAddItem }) {
  if (message.sender === 'user') {
    return (
      <div className="self-end max-w-[85%] rounded-lg rounded-tr-sm bg-light-primary text-light-on-primary px-3.5 py-2.5 font-body text-body-md whitespace-pre-wrap break-words">
        {message.text}
      </div>
    );
  }
  const staff = message.sender === 'staff';
  return (
    <div className="flex flex-col gap-gutter-sm">
      {message.text && (
        <div className="flex items-start gap-2 max-w-[90%]">
          <span className="w-7 h-7 rounded-full bg-light-surface-variant text-light-primary flex items-center justify-center shrink-0 mt-0.5">
            <Icon name={staff ? 'support_agent' : 'smart_toy'} className="text-body-md" />
          </span>
          <div className="rounded-lg rounded-tl-sm bg-light-surface-container-lowest border border-light-outline-variant p-3 font-body text-body-md text-light-on-surface break-words">
            {staff && <span className="block font-label text-label-sm text-light-primary mb-1">Hues staff</span>}
            <RichText text={message.text} />
          </div>
        </div>
      )}
      {message.cards?.map((card, i) => (
        <div key={i} className="flex items-start gap-2 max-w-[92%]">
          <span className="w-7 shrink-0" />
          <Card card={card} onAddItem={onAddItem} />
        </div>
      ))}
    </div>
  );
}
