import { useEffect, useRef } from 'react';
import MessageBubble from './MessageBubble';

export default function MessageList({ messages, greeting, typing, onAddItem }) {
  const endRef = useRef(null);
  useEffect(() => {
    const el = endRef.current?.parentElement;
    if (!el) return;
    // Keep the newest user question and assistant answer visible at the bottom.
    el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
  }, [messages, typing]);

  const all = [{ id: 'greeting', sender: 'bot', text: greeting, cards: [] }, ...messages];
  return (
    <div id="chat-messages" className="no-scrollbar h-[340px] overflow-y-auto overflow-x-hidden p-gutter-md bg-light-surface flex flex-col gap-gutter-md" aria-live="polite">
      {all.map((m) => (
        <MessageBubble key={m.id} message={m} onAddItem={onAddItem} />
      ))}
      <div ref={endRef} />
    </div>
  );
}
