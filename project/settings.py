from pathlib import Path
import os
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
SECRET_KEY=os.getenv("SECRET_KEY","dev")
DEBUG=bool(int(os.getenv("DEBUG","1")))
ALLOWED_HOSTS=[h.strip() for h in os.getenv("ALLOWED_HOSTS","").split(",") if h]
INSTALLED_APPS=['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','rest_framework','channels','accounts','core','recs','rag','ui']
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF='project.urls'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.debug','django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION='project.wsgi.application'; ASGI_APPLICATION='project.asgi.application'
DATABASES={'default': {'ENGINE':'django.db.backends.sqlite3','NAME': BASE_DIR/'db.sqlite3'}}
AUTH_PASSWORD_VALIDATORS=[]; LANGUAGE_CODE='en-us'; TIME_ZONE='Asia/Kolkata'; USE_I18N=True; USE_TZ=True
STATIC_URL='/static/'; STATICFILES_DIRS=[BASE_DIR/'static']; DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
REST_FRAMEWORK={'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.AllowAny']}
TMDB_API_KEY=os.getenv('TMDB_API_KEY',''); MODEL_DIR=str(BASE_DIR/'models'); os.makedirs(MODEL_DIR, exist_ok=True)
LOGIN_REDIRECT_URL='ui:app'
LOGOUT_REDIRECT_URL = '/'

LOGIN_URL = 'login'


# --- Public portfolio demo (MOVIEWISE_DEMO=1, e.g. on Render) ---------------
# Visitors are signed in to one shared demo account automatically, and the
# Llama 3.2 explanations come from demo/explanations.json, recorded on a
# machine that runs Ollama (python manage.py build_demo). Off by default.
DEMO = os.getenv("MOVIEWISE_DEMO", "") in ("1", "true", "yes")
DEMO_USERNAME = "demo"
if DEMO:
    MIDDLEWARE.insert(MIDDLEWARE.index('django.contrib.auth.middleware.AuthenticationMiddleware') + 1,
                      'core.demo.DemoLoginMiddleware')
    TEMPLATES[0]['OPTIONS']['context_processors'].append('core.demo.context')
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
    STATIC_ROOT = BASE_DIR / 'staticfiles'
    try:
        import whitenoise  # noqa: F401
        MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
    except ImportError:
        pass
