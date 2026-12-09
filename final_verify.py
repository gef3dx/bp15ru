import django, os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.test import Client
c = Client(HTTP_HOST='localhost')

f = open('verify_output.txt', 'w', encoding='utf-8')

for path in ['/', '/contacts/', '/bureau/', '/ossetia/', '/dmc-mice/', '/programs/', '/exclusive/']:
    r = c.get(path)
    content = r.content.decode('utf-8')
    print('=' * 50, file=f)
    print(path, file=f)
    print('=' * 50, file=f)
    checks = ['hero', 'БЮРО', 'Осетия', 'footer', 'navigation', 'modal', 'Подобрать программу']
    if path == '/':
        checks += ['DMC', 'Гастрономия', 'Схема маршрутов', 'Владикавказ', 'Алагир', 'Цей', 'Фиагдон']
    elif path == '/ossetia/':
        checks += ['Схема маршрутов', 'Городские отели', 'Горные отели', 'Парк Отель']
    elif path == '/contacts/':
        checks += ['Пять шагов', 'Карта и офис']
    for check in checks:
        found = check in content
        print('  {}: {}'.format(check, 'OK' if found else 'MISSING'), file=f)

f.close()
print('Done. Check verify_output.txt')