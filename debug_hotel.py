import django, os, sys, re
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.test import Client
c = Client(HTTP_HOST='localhost')
r = c.get('/ossetia/')
content = r.content.decode('utf-8')

f = open('hotel_debug.txt', 'w', encoding='utf-8')

matches = list(re.finditer(r'(hotel|отель|Hotel|Отель|Парк|hotel-card|grid-4|tab-panel)', content, re.IGNORECASE))
for m in matches:
    start = max(0, m.start()-100)
    end = min(len(content), m.end()+200)
    print('--- MATCH ---', file=f)
    print(content[start:end], file=f)
    print(file=f)

f.close()
print('Done')