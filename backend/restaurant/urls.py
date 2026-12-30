from django.urls import path

from restaurant import views

urlpatterns = [
    path("chat/", views.ChatView.as_view()),
    path("chat/history/", views.ChatHistoryView.as_view()),
    path("info/", views.InfoView.as_view()),
    path("categories/", views.CategoryListView.as_view()),
    path("menu/", views.MenuListView.as_view()),
    path("menu/recommendations/", views.RecommendationsView.as_view()),
    path("menu/<int:pk>/", views.MenuDetailView.as_view()),
    path("bookings/", views.BookingCreateView.as_view()),
    path("bookings/<str:reference_code>/", views.BookingDetailView.as_view()),
    path("bookings/<str:reference_code>/cancel/", views.BookingCancelView.as_view()),
    path("orders/", views.OrderCreateView.as_view()),
    path("orders/<str:reference_code>/", views.OrderDetailView.as_view()),
    path("faqs/", views.FAQListView.as_view()),
    path("handoff/", views.HandoffView.as_view()),
]
