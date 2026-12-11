from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from lab4.models import Book


@require_GET
def cors_test(request):
    return JsonResponse({
        "message": "Odpowiedz z Django",
        "status": "ok",
    })


@require_GET
def security_demo(request):
    return render(request, 'Lab_7/index.html', {'books': Book.objects.all()})
