from csp.decorators import csp_update
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from backend.activity_logs.api_views import UserActionTrackingView
from backend.backoffice.views import (
    BackofficeDashboardStatsViewSet,
    BackofficeProceduresViewSet,
    BackofficeStaffViewSet,
    BackofficeTeamAutoCreationExclusionsViewSet,
    BackofficeTeamsViewSet,
    BackofficeUsersViewSet,
)
from backend.blog.views import BlogArticleViewSet
from backend.bypass_auth.views import BypassAuthConfigView, BypassAuthLoginView
from backend.constatations.views import ConstatationDocumentDownloadView, ConstatationViewSet
from backend.current_user.views import UserInfoViewSet, logout_view
from backend.faq.views import FAQItemViewSet
from backend.home.views import index_view
from backend.procedures.views import SuiviProcedureViewSet
from backend.proconnect.views import (
    ProConnectAccessConfigView,
    ProConnectAccessRequestView,
    ProConnectRejectedInfoView,
)
from backend.seo.sitemaps import SITEMAPS
from backend.seo.views import RobotsTxtView
from backend.site_content.views import SiteContentViewSet

# API Routes registration
router = DefaultRouter()
router.register("user-info", UserInfoViewSet, basename="user-info")
router.register("suivi-procedure", SuiviProcedureViewSet, basename="suivi-procedure")
router.register(
    "backoffice-procedures", BackofficeProceduresViewSet, basename="backoffice-procedures"
)
router.register(
    "backoffice-dashboard-stats",
    BackofficeDashboardStatsViewSet,
    basename="backoffice-dashboard-stats",
)
router.register("backoffice-staff", BackofficeStaffViewSet, basename="backoffice-staff")
router.register("backoffice-users", BackofficeUsersViewSet, basename="backoffice-users")
router.register("backoffice-teams", BackofficeTeamsViewSet, basename="backoffice-teams")
router.register(
    "backoffice-team-exclusions",
    BackofficeTeamAutoCreationExclusionsViewSet,
    basename="backoffice-team-exclusions",
)

router.register("constatations", ConstatationViewSet, basename="constatation")
router.register("faq-items", FAQItemViewSet, basename="faq-item")
router.register("site-content", SiteContentViewSet, basename="site-content")
router.register("blog-articles", BlogArticleViewSet, basename="blog-article")


# Admin Routes
if settings.ENABLE_ADMIN:
    urlpatterns = [path(f"{settings.ADMIN_URL_NAME}/", admin.site.urls)]
else:
    urlpatterns = []

# API Routes
urlpatterns.extend(
    [
        path(
            "api/constatations/<int:pk>/documents/<str:doc_type>/",
            ConstatationDocumentDownloadView.as_view(),
            name="constatation-document-download",
        ),
        path(
            "api/bypass-auth/config/",
            BypassAuthConfigView.as_view(),
            name="bypass-auth-config",
        ),
        path(
            "api/bypass-auth/login/",
            BypassAuthLoginView.as_view(),
            name="bypass-auth-login",
        ),
        path(
            "api/track-action/",
            UserActionTrackingView.as_view(),
            name="track-user-action",
        ),
        path(
            "api/proconnect/rejected-info/",
            ProConnectRejectedInfoView.as_view(),
            name="proconnect-rejected-info",
        ),
        path(
            "api/proconnect/demander-acces/",
            ProConnectAccessRequestView.as_view(),
            name="proconnect-demander-acces",
        ),
        path(
            "api/backoffice/proconnect-config/",
            ProConnectAccessConfigView.as_view(),
            name="backoffice-proconnect-config",
        ),
        path("api/chatbot/", include("backend.chatbot.urls")),
        path("api/", include(router.urls)),
        path("logout/", logout_view, name="logout"),
    ]
)

# API Schema & Documentation
if settings.DEBUG and settings.ENV_NAME == "dev":
    urlpatterns.extend(
        [
            path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
            path(
                "api/swagger/",
                csp_update(
                    {
                        "style-src": ["https://cdn.jsdelivr.net"],
                        "script-src": ["https://cdn.jsdelivr.net", "'unsafe-inline'"],
                        "img-src": ["https://cdn.jsdelivr.net"],
                    }
                )(SpectacularSwaggerView.as_view(url_name="schema")),
                name="swagger-ui",
            ),
        ]
    )


# OIDC Routes
if settings.PROCONNECT_ENABLED:
    urlpatterns.append(path("oidc/", include("mozilla_django_oidc.urls")))

# Protected Frontend Routes
urlpatterns.append(
    re_path(
        r"^signalements-dn/(?P<dossier_id>\d+)/?$",
        RedirectView.as_view(url="/suivi-procedure/%(dossier_id)s/", permanent=True),
    )
)


# Sentry Debug
if getattr(settings, "SENTRY_DEBUG", False):
    from backend.sentry.views import sentry_debug_view

    urlpatterns.append(re_path(r"^sentry-debug/?$", sentry_debug_view))


# Robots.txt & sitemap.xml Routes
urlpatterns.append(path("robots.txt", RobotsTxtView.as_view(), name="robots_txt"))
urlpatterns.append(
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": SITEMAPS},
        name="django.contrib.sitemaps.views.sitemap",
    )
)

# Media files in debug / local dev
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Frontend Routes
# This is a catch-all pattern that serves the compiled frontend.
# It must be placed at the very end of urlpatterns so that it doesn't
# intercept requests intended for other routes like API, Admin, or OIDC.
admin_url = settings.ADMIN_URL_NAME.rstrip("/")
urlpatterns.append(
    re_path(
        r"^(?!%s|api|oidc|sentry-debug|robots\.txt|sitemap\.xml|media).*" % admin_url,
        index_view,
        name="index",
    )
)
