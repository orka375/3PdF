from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import path
from . import views
from . import features
from . import planning
from . import swisstopo
from . import login_symbols
from . import rapports
from . import rapport_templates
from . import map_layers
from . import shared_files
from . import units

urlpatterns = [
    path('api/units/', units.units_api),
    path('api/units/assign/', units.assign),
    path('api/files/', shared_files.files_api),
    path('api/files/<uuid:identifier>/download/', shared_files.download),
    path("assets/<path:asset>", views.app_asset),
    path("", views.entry),
    path("dev/", views.dev_home),
    path("gast/", views.guest_home),
    path("api/dev/users/", views.dev_users),
    path("login/", login_symbols.symbol_login, name="login"),
    path("api/login-symbols/", login_symbols.settings_api),
    path("logout/", LogoutView.as_view(next_page="/login/"), name="logout"),
    path("admin/", admin.site.urls),
    path("api/session/", views.session),
    path("api/map/", views.map_records),
    path("api/map/layers/", map_layers.layers),
    path("api/map/swisstopo/", swisstopo.swisstopo_link),
    path("api/people/", views.people),
    path("api/status/", views.status_reports),
    path("api/configuration/", features.configuration),
    path("api/requests/", features.feature_requests),
    path("api/planning/", planning.planning),
    path("api/rapports/", rapports.rapports),
    path("api/rapport-templates/", rapport_templates.templates_api),
    path("api/planning/attachments/<uuid:identifier>/", planning.attachment),
]
