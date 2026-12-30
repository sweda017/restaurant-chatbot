import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import config from '../../config/restaurant.config';
import ChatWidget from './ChatWidget';

const baseChat = (over = {}) => ({
  messages: [], typing: false, status: 'bot', send: vi.fn(), clear: vi.fn(), ...over,
});

describe('ChatWidget', () => {
  it('shows greeting, quick replies and sends typed messages', () => {
    const chat = baseChat();
    render(<ChatWidget chat={chat} config={config} open onOpenChange={() => {}} />);
    expect(screen.getByText(/Welcome to/)).toBeTruthy();
    fireEvent.click(screen.getByText('Book a table'));
    expect(chat.send).toHaveBeenCalledWith('Book a table');
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'veg dishes' } });
    fireEvent.click(screen.getByLabelText('Send message'));
    expect(chat.send).toHaveBeenCalledWith('veg dishes');
  });

  it('hides quick replies once the chat has started and clears the chat with the icon', () => {
    const chat = baseChat({ messages: [{ id: 'a', sender: 'user', text: 'hi', cards: [] }] });
    render(<ChatWidget chat={chat} config={config} open onOpenChange={() => {}} />);
    expect(screen.queryByText('Book a table')).toBeNull();
    expect(screen.queryByText('Staff')).toBeNull();
    fireEvent.click(screen.getByLabelText('Clear chat'));
    expect(chat.clear).toHaveBeenCalled();
  });

  it('renders menu and booking cards and lets you add a dish', () => {
    const onAddItem = vi.fn();
    const item = { type: 'menu_item', id: 1, name: 'Paneer Butter Masala', price: 16.5, is_veg: true, is_available: true, spice_level: 'Medium', allergens: ['Dairy'] };
    const booking = { type: 'booking', reference_code: 'HUE-8421', status: 'confirmed', date: '2026-12-18', time: '7:30 PM', guests: 4 };
    const chat = baseChat({ messages: [{ id: 'a', sender: 'bot', text: 'Here you go', cards: [item, booking] }] });
    render(<ChatWidget chat={chat} config={config} open onOpenChange={() => {}} onAddItem={onAddItem} />);
    fireEvent.click(screen.getByText('Add'));
    expect(onAddItem).toHaveBeenCalledWith(item);
    expect(screen.getByText(/HUE-8421/)).toBeTruthy();
  });

  it('shows Unavailable instead of Add for sold-out dishes', () => {
    const item = { type: 'menu_item', id: 2, name: 'Gobi', price: 13.5, is_veg: true, is_available: false, spice_level: 'Hot', allergens: [] };
    render(<ChatWidget chat={baseChat({ messages: [{ id: 'b', sender: 'bot', text: '', cards: [item] }] })} config={config} open onOpenChange={() => {}} />);
    expect(screen.getByText('Unavailable')).toBeTruthy();
  });
});
