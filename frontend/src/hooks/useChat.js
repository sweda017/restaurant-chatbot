import { useCallback, useEffect, useRef, useState } from 'react';
import { errorMessage, getHistory, sendMessage } from '../api/chatApi';
import { uuid } from '../utils/format';

function loadSessionId(key) {
  try {
    let id = localStorage.getItem(key);
    if (!id) {
      id = uuid();
      localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return uuid(); // storage blocked: session lasts until reload
  }
}

const fromServer = (m) => ({
  id: `srv-${m.id}`,
  sender: m.sender,
  text: m.message,
  cards: m.cards || [],
});

/** Chat state: session UUID in localStorage, history, typing indicator, clear chat, staff hand-off polling. */
export default function useChat(config) {
  const [sessionId, setSessionId] = useState(() => loadSessionId(config.sessionStorageKey));
  const [messages, setMessages] = useState([]);
  const [typing, setTyping] = useState(false);
  const [status, setStatus] = useState('bot');
  const lastStaffId = useRef(0);
  const busy = useRef(false);
  const seq = useRef(0);
  const nextId = () => `loc-${++seq.current}`;

  const push = useCallback((msg) => setMessages((prev) => [...prev, { id: nextId(), cards: [], ...msg }]), []);

  // restore previous conversation for this session
  useEffect(() => {
    let cancelled = false;
    getHistory(sessionId)
      .then((data) => {
        if (cancelled) return;
        setStatus(data.status || 'bot');
        setMessages(data.messages.map(fromServer));
        const staffIds = data.messages.filter((m) => m.sender === 'staff').map((m) => m.id);
        lastStaffId.current = staffIds.length ? Math.max(...staffIds) : 0;
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  // while a human is handling the chat, poll for their replies
  useEffect(() => {
    if (status !== 'handoff') return undefined;
    const timer = setInterval(() => {
      getHistory(sessionId)
        .then((data) => {
          const fresh = data.messages.filter((m) => m.sender === 'staff' && m.id > lastStaffId.current);
          if (fresh.length) {
            lastStaffId.current = Math.max(...fresh.map((m) => m.id));
            setMessages((prev) => [...prev, ...fresh.map(fromServer)]);
          }
          if (data.status !== 'handoff') setStatus(data.status);
        })
        .catch(() => {});
    }, 6000);
    return () => clearInterval(timer);
  }, [status, sessionId]);

  const send = useCallback(
    async (text) => {
      const clean = (text || '').trim();
      if (!clean || busy.current) return;
      busy.current = true;
      push({ sender: 'user', text: clean });
      setTyping(true);
      try {
        const res = await sendMessage(sessionId, clean);
        push({ sender: 'bot', text: res.reply, cards: res.cards || [] });
        if (res.status) setStatus(res.status);
      } catch (err) {
        const rateLimited = err?.response?.status === 429;
        push({
          sender: 'bot',
          text: rateLimited ? errorMessage(err) : "Sorry, I'm having trouble connecting. Please try again in a moment.",
        });
      } finally {
        setTyping(false);
        busy.current = false;
      }
    },
    [push, sessionId],
  );

  /** A bot-styled message created by the page itself (e.g. "Added X to your order"). */
  const pushBot = useCallback((text, cards = []) => push({ sender: 'bot', text, cards, local: true }), [push]);

  /** Wipe the visible chat and start a fresh conversation (new session id). */
  const clear = useCallback(() => {
    const id = uuid();
    try {
      localStorage.setItem(config.sessionStorageKey, id);
    } catch {
      /* storage blocked – session id only lives in memory */
    }
    lastStaffId.current = 0;
    setMessages([]);
    setStatus('bot');
    setTyping(false);
    setSessionId(id);
  }, [config.sessionStorageKey]);

  return { sessionId, messages, typing, status, send, pushBot, clear };
}
