from django.urls import path

from .views import login_api, receptionnistes_api


urlpatterns = [
    path("login/", login_api, name="api_login"),
    path("receptionnistes/", receptionnistes_api, name="api_receptionnistes"),
    path("receptionnistes/<int:pk>/", receptionnistes_api, name="api_receptionniste_detail"),
]
