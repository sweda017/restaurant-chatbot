// Everything project-specific lives here, so the same chat components can serve the clothing bot later.
export default {
  project: 'restaurant',
  brandName: 'Hues Restaurant',
  tagline: 'Wood-Fired Bistro · Anna Nagar, Chennai',
  locationLabel: 'Anna Nagar, Chennai',
  heroImage:
    'https://lh3.googleusercontent.com/aida/ALJJyrCQdD3OFIPfzuhYRpCADc72zXJNmVR9lT6pk2CuKHaTnuy1D7MKvkOYvqICIvGrKE3GzlzlmWIGsjH0-FG4GmEJPxtU8L8if8LCxpbQJ39RZkOKyHj1Djv2lt_mowWLe51ilok1nJwtV8xZWQe8L5PcxSAvwPjqpsL8CaAgra8N-0n4iIOaF91iHpxdXNjzu3I_lbOajhpNgDcqLmDEInToz5oDSEu2-E2z4VuDT3FmMm_p6tkpIi496nU',
  assistantName: 'Hues AI Concierge',
  assistantSubtitle: 'Menu · Bookings · Orders · Staff',
  sessionStorageKey: 'hues_chat_session_id',
  demoOrderCode: 'ORD-4912', // created by `manage.py seed_restaurant`
  greeting:
    "Welcome to **Hues Restaurant, Anna Nagar**! I can help you browse veg or non-veg dishes, check allergens, book a table, place an order, or track delivery.",
  inputPlaceholder: 'Ask about menu, veg options, booking...',
  // Shown only when a chat is starting (no messages yet)
  quickReplies: [
    { label: 'Book a table', text: 'Book a table' },
    { label: 'Show me menu', text: 'Show me menu' },
    { label: 'Track order', text: 'Track my order' },
  ],
  reservationTimes: ['6:30 PM', '7:30 PM', '8:30 PM', '9:15 PM'],
  reservationGuests: [2, 4, 6, 8],
  categories: [
    { slug: 'all', label: 'All Dishes' },
    { slug: 'starters', label: 'Small Plates & Starters' },
    { slug: 'curries', label: 'Artisanal Curries' },
    { slug: 'south-indian', label: 'South Indian Favourites' },
    { slug: 'rice-biryani', label: 'Rice & Biryani' },
    { slug: 'bowls', label: 'Spiced Bowls & Mains' },
    { slug: 'flatbreads', label: 'Breads & Flatbreads' },
    { slug: 'desserts', label: 'Desserts' },
    { slug: 'drinks', label: 'Drinks & Mocktails' },
  ],
};
