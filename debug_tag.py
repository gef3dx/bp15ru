import django, os, sys
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from dashboard.templatetags import dashboard_content
from dashboard.models import Page, Section

f = open('debug_tag_out.txt', 'w', encoding='utf-8')

# Test the tag directly
page = Page.objects.get(slug='ossetia')
section = page.sections.filter(kind='hotels').first()
print('Section:', section, file=f)
if section:
    result = dashboard_content.get_hotels_by_category(section)
    print('Result:', result, file=f)
    for cat, hotels in result.items():
        print(f'  {cat}: {len(hotels)} hotels', file=f)
        for h in hotels:
            print(f'    {h.name} - {h.category}', file=f)

# Test template rendering
from django.test import Client
c = Client(HTTP_HOST='localhost')
r = c.get('/ossetia/')
content = r.content.decode('utf-8')
print('--- CONTENT SNIPPET ---', file=f)
idx = content.find('city-hotels')
if idx >= 0:
    print(content[max(0,idx-200):idx+500], file=f)
else:
    print('city-hotels not found', file=f)

f.close()
print('Done')