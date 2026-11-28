from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from . import views
from . import features
from . import planning
from . import swisstopo

urlpatterns = [
    path("", views.home),
    path("login/", LoginView.as_view(template_name="kartenserver/login.html"), name="login"),
    path("logout/", LogoutView.as_view(next_page="/login/"), name="logout"),
    path("admin/", admin.site.urls),
    path("api/session/", views.session),
    path("api/map/", views.map_records),
    path("api/map/swisstopo/", swisstopo.swisstopo_link),
    path("api/people/", views.people),
    path("api/status/", views.status_reports),
    path("api/configuration/", features.configuration),
    path("api/requests/", features.feature_requests),
    path("api/planning/", planning.planning),
    path("api/planning/attachments/<uuid:identifier>/", planning.attachment),
]
