import django, os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.test import Client
c = Client(HTTP_HOST='localhost')
r = c.get('/ossetia/')
content = r.content.decode('utf-8')

f = open('ossetia_test.txt', 'w', encoding='utf-8')
print('Status:', r.status_code, file=f)
print('Has Парк Отель:', 'Парк Отель' in content, file=f)
print('Has Горный отель:', 'Горный отель' in content, file=f)
print('Has hotel-card:', 'hotel-card' in content, file=f)
print('Length:', len(content), file=f)
f.close()
print('Done')