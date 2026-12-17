PAGE_PATHS = ("/", "/bureau/", "/ossetia/", "/dmc-mice/", "/programs/", "/exclusive/", "/contacts/")
PRIVACY_PATH = "/privacy/"
FORM_NAMES = ("trip-request", "contact-request")
TRIP_FORMATS = ("Индивидуальная поездка", "Группа", "DMC / MICE", "Корпоративная программа", "Эксклюзив")
CONTACT_FORMATS = ("Частная поездка", "Группа", "DMC / MICE", "Корпоративная программа", "Эксклюзив")
TOKEN_SALT = "buro.inquiry.v1"
TOKEN_MAX_AGE = 48 * 60 * 60
CONSENT_TEXT = "Согласен(на) на обработку персональных данных в соответствии с Политикой обработки персональных данных."

DEFAULT_MENU_ITEMS = (
    {"label": "БЮРО", "url": "/bureau/", "open_in_new_tab": False},
    {"label": "Об Осетии", "url": "/ossetia/", "open_in_new_tab": False},
    {"label": "DMC и MICE", "url": "/dmc-mice/", "open_in_new_tab": False},
    {"label": "Программы", "url": "/programs/", "open_in_new_tab": False},
    {"label": "Эксклюзив", "url": "/exclusive/", "open_in_new_tab": False},
    {"label": "Контакты", "url": "/contacts/", "open_in_new_tab": False},
)
