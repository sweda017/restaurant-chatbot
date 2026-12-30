from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Hues Restaurant Admin"
admin.site.site_title = "Hues Admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/restaurant/", include("restaurant.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
