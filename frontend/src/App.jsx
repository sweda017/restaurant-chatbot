import { useCallback, useEffect, useState } from 'react';
import { getInfo, getRecommendations } from './api/chatApi';
import ChatWidget from './components/chat/ChatWidget';
import Footer from './components/page/Footer';
import Header from './components/page/Header';
import Hero from './components/page/Hero';
import HoursDelivery from './components/page/HoursDelivery';
import MenuSection from './components/page/MenuSection';
import OrderModal from './components/page/OrderModal';
import OrderTracker from './components/page/OrderTracker';
import ReservationSection from './components/page/ReservationSection';
import config from './config/restaurant.config';
import useCart from './hooks/useCart';
import useChat from './hooks/useChat';
import { money } from './utils/format';

export default function App() {
  const chat = useChat(config);
  const cart = useCart();
  const [chatOpen, setChatOpen] = useState(false); // closed on load; opens when the visitor taps the launcher
  const [orderOpen, setOrderOpen] = useState(false);
  const [diet, setDiet] = useState('all');
  const [info, setInfo] = useState(null);
  const [featured, setFeatured] = useState(null);
  const [trackCode, setTrackCode] = useState(config.demoOrderCode);

  useEffect(() => {
    getInfo().then(setInfo).catch(() => {});
    getRecommendations().then((list) => setFeatured(list[0] || null)).catch(() => {});
  }, []);

  const askBot = useCallback(
    (text) => {
      setChatOpen(true);
      chat.send(text);
    },
    [chat],
  );

  const addToCart = useCallback(
    (item) => {
      cart.add(item);
      chat.pushBot(`Added **${item.name}** (${money(item.price)}) to your order.`);
    },
    [cart, chat],
  );

  const onOrderPlaced = (order) => {
    setOrderOpen(false);
    setTrackCode(order.reference_code);
    setChatOpen(true);
    chat.pushBot(
      `Order **${order.reference_code}** placed for ${order.order_type}! Track it anytime with code \`${order.reference_code}\`.`,
      [{ type: 'order', ...order }],
    );
  };

  const onBooked = (booking) => {
    chat.pushBot(`Your table is booked! Reference **${booking.reference_code}**.`, [{ type: 'booking', ...booking }]);
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Header config={config} cartCount={cart.count} onOpenCart={() => setOrderOpen(true)} />

      <main id="top" className="flex-1 pb-28">
        <Hero config={config} info={info} featured={featured} onAdd={addToCart} onOpenChat={() => setChatOpen(true)} />

        <MenuSection
          config={config}
          diet={diet}
          onDietChange={setDiet}
          cart={cart}
          onAdd={addToCart}
          onOpenCart={() => setOrderOpen(true)}
          onAskBot={askBot}
        />

        <section id="reservations" className="max-w-7xl mx-auto px-gutter-md sm:px-gutter-lg pb-section">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-start">
            <ReservationSection config={config} onBooked={onBooked} />
            <div id="track-order" className="lg:col-span-6 flex flex-col gap-gutter-lg">
              <OrderTracker externalCode={trackCode} />
              <HoursDelivery info={info} onAskStaff={() => askBot('Connect me to staff')} />
            </div>
          </div>
        </section>
      </main>

      <Footer config={config} info={info} />

      <OrderModal open={orderOpen} cart={cart} onClose={() => setOrderOpen(false)} onPlaced={onOrderPlaced} />

      <ChatWidget chat={chat} config={config} open={chatOpen} onOpenChange={setChatOpen} onAddItem={addToCart} />
    </div>
  );
}
