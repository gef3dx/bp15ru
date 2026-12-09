import django, os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from dashboard.models import Page, Section

f = open('debug_full.txt', 'w', encoding='utf-8')

ossetia = Page.objects.get(slug='ossetia')
for s in ossetia.sections.all().order_by('order'):
    print(f'kind={s.kind}, eyebrow={s.eyebrow}', file=f)

# Check template logic
from django.test import Client
c = Client(HTTP_HOST='localhost')
r = c.get('/ossetia/')
content = r.content.decode('utf-8')

# Check for specific markers
print('--- FULL CONTENT CHECK ---', file=f)
print('atlas:', 'Схема маршрутов' in content, file=f)
print('hotels section kind:', 'hotels' in content or 'Отели' in content, file=f)
print('city-hotels tab:', 'city-hotels' in content, file=f)
print('mountain-hotels tab:', 'mountain-hotels' in content, file=f)
print('grid-4:', 'grid-4' in content, file=f)
print('hotel-card:', 'hotel-card' in content, file=f)
print('Парк Отель:', 'Парк Отель' in content, file=f)

f.close()
print('Done')