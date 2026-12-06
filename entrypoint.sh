#!/usr/bin/env sh
set -e

echo "Aplicando migrações no banco de dados..."
python manage.py migrate --noinput

echo "Carregando cidades e aeroportos iniciais (idempotente)..."
python manage.py seed_lugares

if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  echo "Garantindo superusuário inicial..."
  python manage.py shell -c "
import os
from django.contrib.auth import get_user_model
User = get_user_model()
u = os.environ['DJANGO_SUPERUSER_USERNAME']
p = os.environ['DJANGO_SUPERUSER_PASSWORD']
e = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')
if not User.objects.filter(username=u).exists():
    User.objects.create_superuser(username=u, email=e, password=p)
    print(f'Superusuário {u} criado.')
else:
    print(f'Superusuário {u} já existe.')
"
fi

echo "Iniciando Gunicorn na porta ${PORT:-8000}..."
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers 2 \
  --timeout 120
