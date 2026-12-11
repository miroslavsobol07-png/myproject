from django.urls import path
from . import views
from .routes import laboratory_urls

urlpatterns = laboratory_urls(6)
urlpatterns += [
    path('api/cors-test/', views.cors_test, name='cors_test'),
    path('lab7/', views.security_demo, name='security_demo'),
]
