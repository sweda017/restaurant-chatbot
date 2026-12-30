# REST API – `/api/restaurant/`

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/chat/` | `{session_id (UUID), message}` → `{reply, cards[], quick_replies[], status}` (429 when rate-limited) |
| GET | `/chat/history/?session_id=` | `{status, messages[{id, sender, message, cards, quick_replies, created_at}]}` |
| GET | `/info/` | Name, address, phone, `hours_summary`, `today` {hours, is_open_now}, `delivery_info` |
| GET | `/categories/` | Categories |
| GET | `/menu/?category=&veg=true\|false&max_price=&q=` | Menu search and filters |
| GET | `/menu/{id}/` | Item detail with ingredients / allergens |
| GET | `/menu/recommendations/` | Popular and available items |
| POST | `/bookings/` | `{name, phone, date YYYY-MM-DD, time "7:30 PM", guests, special_request?}` → 201 + `reference_code` (409 slot full / closed, 400 invalid) |
| GET | `/bookings/{ref}/` | Booking status |
| PATCH | `/bookings/{ref}/cancel/` | Cancel booking |
| POST | `/orders/` | `{items[{menu_item_id\|name, quantity}], order_type, delivery_address?, name, phone}` → 201 (total computed server-side) |
| GET | `/orders/{ref}/` | Status (`placed/preparing/out_for_delivery/delivered/cancelled`), items, total, `eta_minutes` |
| GET | `/faqs/` | FAQs |
| POST | `/handoff/` | `{session_id, reason?}` → request staff contact |
| — | `/admin/` | Django admin (menu, bookings, orders, chats, hand-offs, CSV export) |

## Card types returned by `/chat/`
`menu_item`, `booking`, `order_draft`, `order`, `handoff` – rendered by `MenuCard`, `BookingCard`, `CartSummary`.

## Groq tools (`restaurant/tools.py`)
`search_menu`, `get_opening_hours`, `check_table_availability`, `create_booking`, `add_to_order`, `place_order`,
`get_order_status`, `get_delivery_info`, `request_staff`.
