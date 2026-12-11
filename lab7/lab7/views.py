import json
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from lab4.models import Book
from .forms import BookForm


def index(request):
    genres = Book.objects.order_by('genre').values_list('genre', flat=True).distinct()
    return render(request, 'Lab_7/index.html', {'genres': genres, 'form': BookForm(), 'books': Book.objects.all()})


@require_POST
def add_book(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'ok': False, 'error': 'Niepoprawny JSON.'}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({'ok': False, 'error': 'Prześlij obiekt JSON.'}, status=400)

    for field in ['title', 'author', 'description', 'genre', 'added_on']:
        if field in data and not isinstance(data[field], str):
            return JsonResponse({'ok': False, 'error': 'Niepoprawne pole: ' + field}, status=400)
    for field in ['year', 'rating']:
        if field in data and type(data[field]) not in (str, int):
            return JsonResponse({'ok': False, 'error': 'Niepoprawne pole: ' + field}, status=400)
    if 'available' in data and type(data['available']) is not bool:
        return JsonResponse({'ok': False, 'error': 'Dostępność musi być true lub false.'}, status=400)

    form = BookForm(data)
    if not form.is_valid():
        errors = form.errors.get_json_data()
        messages = []
        for field, items in errors.items():
            label = form.fields[field].label
            messages.append(str(label) + ': ' + items[0]['message'])
        return JsonResponse({'ok': False, 'error': ' '.join(messages)}, status=400)

    book = form.save()
    return JsonResponse({'ok': True, 'id': book.id, 'title': book.title}, status=201)


@require_GET
def books_api(request):
    books = Book.objects.all()
    available = request.GET.get('available', '')
    if available == 'true':
        books = books.filter(available=True)
    elif available == 'false':
        books = books.filter(available=False)
    elif available != '':
        return JsonResponse({'error': 'Parametr available musi mieć wartość true lub false.'}, status=400)

    genre = request.GET.get('genre', '')
    if genre:
        books = books.filter(genre=genre)

    min_rating = request.GET.get('min_rating', '')
    if min_rating:
        if min_rating not in ['1', '2', '3', '4', '5']:
            return JsonResponse({'error': 'Minimalna ocena musi wynosić od 1 do 5.'}, status=400)
        books = books.filter(rating__gte=int(min_rating))

    sort = request.GET.get('sort', 'title')
    sorting = {
        'title': 'title',
        '-title': '-title',
        '-year': '-year',
        '-rating': F('rating').desc(nulls_last=True),
        '-added_on': F('added_on').desc(nulls_last=True),
    }
    if sort not in sorting:
        return JsonResponse({'error': 'Nieprawidłowy sposób sortowania.'}, status=400)
    books = books.order_by(sorting[sort], 'id')

    limit = request.GET.get('limit', '')
    if limit:
        try:
            limit = int(limit)
        except ValueError:
            return JsonResponse({'error': 'Limit musi być liczbą od 1 do 100.'}, status=400)
        if not 1 <= limit <= 100:
            return JsonResponse({'error': 'Limit musi być liczbą od 1 do 100.'}, status=400)
        books = books[:limit]

    items = list(books.values(
        'id', 'title', 'author', 'description', 'year', 'genre', 'available',
        'rating', 'added_on',
    ))
    return JsonResponse({'items': items}, json_dumps_params={'ensure_ascii': False, 'indent': 2})


@require_GET
def cors_test(request):
    return JsonResponse({"message": "Odpowiedz z Django", "status": "ok"})
