# Hues Restaurant Chatbot
Restaurant website with a chatbot for menu, prices, table booking and cart.

**Tools:** Django, PostgreSQL, React, Vite, Tailwind, Groq AI (optional)

## Run
Create a PostgreSQL database (`CREATE DATABASE hues;`), then:

    cd backend
    copy .env.example .env      (add your database login and key)
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed_restaurant
    python manage.py runserver

In a second terminal:

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173

## Screenshots
Add screenshots here.
