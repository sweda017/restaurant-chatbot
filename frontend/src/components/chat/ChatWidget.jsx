import { useState } from 'react';
import Icon from '../Icon';
import MessageList from './MessageList';
import QuickReplies from './QuickReplies';

/**
 * Floating chatbot. Controlled from outside (`chat` = useChat(), `open`/`onOpenChange`),
 * so the page and the embed snippet can both drive it.
 */
export default function ChatWidget({ chat, config, open, onOpenChange, onAddItem }) {
  const [draft, setDraft] = useState('');

  const submit = (e) => {
    e.preventDefault();
    const text = draft.trim();
    if (!text) return;
    setDraft('');
    chat.send(text);
  };

  return (
    <div className="fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-40 flex flex-col items-end gap-gutter-sm max-w-[calc(100vw-2rem)]">
      <section
        hidden={!open}
        aria-label={`${config.brandName} AI Chatbot`}
        className="w-[360px] sm:w-[390px] max-w-full rounded-xl bg-light-surface-container-lowest border border-light-outline-variant chatbot-shadow flex flex-col overflow-hidden"
      >
        <header className="bg-light-primary text-light-on-primary px-gutter-md py-3.5 flex items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm min-w-0">
            <span className="w-9 h-9 rounded-full bg-light-primary-container text-light-on-primary flex items-center justify-center shrink-0">
              <Icon name="restaurant_menu" className="text-title-md" />
            </span>
            <div className="flex flex-col min-w-0">
              <span className="font-title text-title-md leading-tight">{config.assistantName}</span>
              <span className="font-body text-body-sm text-light-on-primary-container">
                {chat.status === 'handoff' ? 'Chatting with our team' : config.assistantSubtitle}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={chat.clear}
              title="Clear chat"
              aria-label="Clear chat"
              className="w-8 h-8 rounded-full hover:bg-light-primary-container flex items-center justify-center text-light-on-primary transition-colors"
            >
              <Icon name="delete_sweep" className="text-title-md" />
            </button>
            <button
              type="button"
              onClick={() => onOpenChange(false)}
              aria-label="Minimize chatbot"
              className="w-8 h-8 rounded-full hover:bg-light-primary-container flex items-center justify-center text-light-on-primary transition-colors"
            >
              <Icon name="expand_more" className="text-title-md" />
            </button>
          </div>
        </header>

        <MessageList messages={chat.messages} greeting={config.greeting} typing={chat.typing} onAddItem={onAddItem} />

        {chat.typing && (
          <div className="px-gutter-md py-2 bg-light-surface border-t border-light-outline-variant flex items-center gap-2">
            <span className="font-body text-body-sm text-light-on-surface-variant">Hues AI is checking the kitchen</span>
            <span className="flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-light-primary typing-dot-1" />
              <span className="w-1.5 h-1.5 rounded-full bg-light-primary typing-dot-2" />
              <span className="w-1.5 h-1.5 rounded-full bg-light-primary typing-dot-3" />
            </span>
          </div>
        )}

        {chat.messages.length === 0 && (
          <QuickReplies replies={config.quickReplies} onPick={chat.send} disabled={chat.typing} />
        )}

        <form onSubmit={submit} className="p-3 bg-light-surface-container-lowest border-t border-light-outline-variant flex items-center gap-2">
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={500}
            placeholder={config.inputPlaceholder}
            aria-label="Message"
            className="flex-1 min-w-0 px-3.5 py-2 rounded-md bg-light-surface-container-low border border-light-outline-variant text-light-on-surface font-body text-body-md placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
          <button
            type="submit"
            aria-label="Send message"
            disabled={chat.typing}
            className="w-10 h-10 rounded-md bg-light-primary text-light-on-primary flex items-center justify-center hover:bg-light-primary-container disabled:opacity-60 transition-colors shrink-0"
          >
            <Icon name="send" className="text-title-md" />
          </button>
        </form>
      </section>

      <button
        type="button"
        hidden={open}
        onClick={() => onOpenChange(true)}
        aria-label="Open chat with Hues AI Assistant"
        title="Chat with Hues AI"
        className="relative w-16 h-16 rounded-full bg-light-primary text-light-on-primary chatbot-shadow flex items-center justify-center hover:bg-light-primary-container hover:scale-105 transition-all duration-state-change"
      >
        <Icon name="chat" className="text-headline-md" />
        <span className="absolute top-1 right-1 w-3.5 h-3.5 rounded-full bg-success border-2 border-light-surface" aria-hidden="true" />
      </button>
    </div>
  );
}
