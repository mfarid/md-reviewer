from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from reviews import views

urlpatterns = [
    path("", views.workspace),
    path("ready/", views.ready),
    path("login/", LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("api/v1/workspaces/", views.workspaces),
    path("api/v1/documents/", views.documents),
    path("api/v1/documents/search/", views.search),
    path("api/v1/documents/<uuid:pk>/", views.document),
    path("api/v1/sections/<uuid:pk>/comments/", views.comment),
    path("api/v1/sections/<uuid:pk>/decision/", views.decision),
    path("api/v1/comments/<uuid:pk>/", views.edit),
    path("api/v1/documents/<uuid:pk>/complete/", views.complete),
    path("api/v1/documents/<uuid:pk>/position/", views.position),
    path("api/v1/documents/<uuid:pk>/draft/", views.draft),
    path("api/v1/documents/<uuid:pk>/versions/", views.revision),
    path("api/v1/documents/<uuid:pk>/versions/<uuid:version>/images/", views.attach_images),
    path("api/v1/documents/<uuid:pk>/versions/<uuid:version>/", views.history),
    path("api/v1/documents/<uuid:pk>/export/", views.export),
    path("api/v1/documents/<uuid:pk>/versions/preview/", views.preview),
    path("api/v1/review-items/<uuid:pk>/", views.acknowledge),
    path("api/v1/imports/", views.restore),
]
