from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def spa_index(request):
    index_path = settings.FRONTEND_DIST_DIR / 'index.html'
    if index_path.is_file():
        resp = FileResponse(open(index_path, 'rb'), content_type='text/html; charset=utf-8')
        resp['Cache-Control'] = 'no-store, no-cache, must-revalidate'
        return resp
    return HttpResponse(
        "<h1>Frontend React ainda não compilado</h1>"
        "<p>Execute <code>npm run build</code> em <code>frontend/</code> ou acesse o servidor Vite em "
        "<a href='http://127.0.0.1:5173'>http://127.0.0.1:5173</a>.</p>",
        status=200,
        content_type='text/html; charset=utf-8',
    )


def spa_asset(request, filepath):
    asset_path = (settings.FRONTEND_DIST_DIR / 'assets' / filepath).resolve()
    assets_root = (settings.FRONTEND_DIST_DIR / 'assets').resolve()
    if str(asset_path).startswith(str(assets_root)) and asset_path.is_file():
        if asset_path.suffix == '.js':
            ctype = 'application/javascript; charset=utf-8'
        elif asset_path.suffix == '.css':
            ctype = 'text/css; charset=utf-8'
        elif asset_path.suffix == '.svg':
            ctype = 'image/svg+xml'
        else:
            ctype = 'application/octet-stream'
        return FileResponse(open(asset_path, 'rb'), content_type=ctype)
    return HttpResponse(status=404)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),

    # Rotas Django legadas mantidas para compatibilidade e testes existentes
    path('classic/', include('viagens.urls')),
    path('simulador/', include('simulador.urls')),
    path('core/', include('core.urls')),
    path('lugares/', include('lugares.urls')),

    # Assets e catch-all da SPA React
    re_path(r'^assets/(?P<filepath>.+)$', spa_asset, name='spa_asset'),
    path('', spa_index, name='spa_home'),
    re_path(r'^(?:login|viagens(?:/.*)?|veiculos|lugares-app)/?$', spa_index, name='spa_routes'),
]
