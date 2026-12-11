from hub.settings import *

LAB_LEVEL = 7
INSTALLED_APPS = DJANGO_APPS + ['lab1.apps.Lab1Config', 'lab2.apps.Lab2Config', 'lab3.apps.Lab3Config', 'lab4.apps.Lab4Config', 'lab5.apps.Lab5Config', 'lab6.apps.Lab6Config', 'lab7.apps.Lab7Config']
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
CSRF_FAILURE_VIEW = 'lab3.views.csrf_failure'

from lab7.security import *

INSTALLED_APPS = ['corsheaders'] + INSTALLED_APPS
MIDDLEWARE = ['corsheaders.middleware.CorsMiddleware'] + MIDDLEWARE
