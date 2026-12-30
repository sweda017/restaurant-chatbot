/**
 * Embeddable build: the client adds one <script> tag and gets only the floating chat widget.
 *   <script src="https://cdn.example.com/chatbot-widget.iife.js"
 *           data-project="restaurant"
 *           data-api-base="https://api.example.com/api/restaurant"></script>
 */
import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import ChatWidget from './components/chat/ChatWidget';
import restaurantConfig from './config/restaurant.config';
import useChat from './hooks/useChat';
import './index.css';

const CONFIGS = { restaurant: restaurantConfig }; // add `clothing: clothingConfig` for project B
const script = document.currentScript;
const project = script?.dataset.project || 'restaurant';
if (script?.dataset.apiBase) window.__CHATBOT_API_BASE__ = script.dataset.apiBase;

function ensureFonts() {
  const links = [
    'https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap',
    'https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block',
  ];
  links.forEach((href) => {
    if (document.querySelector(`link[href="${href}"]`)) return;
    const l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = href;
    document.head.appendChild(l);
  });
}

function EmbeddedWidget({ config }) {
  const chat = useChat(config);
  const [open, setOpen] = useState(false);
  // No page cart on a third-party site: "Add" asks the bot to add the dish to the chat order.
  const onAddItem = (item) => {
    setOpen(true);
    chat.send(`Add ${item.name} to my order`);
  };
  return <ChatWidget chat={chat} config={config} open={open} onOpenChange={setOpen} onAddItem={onAddItem} />;
}

const config = CONFIGS[project];
if (config) {
  ensureFonts();
  const host = document.createElement('div');
  host.id = 'chatbot-widget-root';
  document.body.appendChild(host);
  ReactDOM.createRoot(host).render(<EmbeddedWidget config={config} />);
} else {
  console.error(`[chatbot] unknown data-project "${project}"`);
}
