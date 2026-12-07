# security_headers.py - Cabeceras de seguridad en todas las respuestas
#
# Le dicen al navegador que no adivine tipos de archivo, que no deje meter la pagina en un
# iframe ajeno (clickjacking), que use HTTPS siempre y desde donde puede cargar recursos.

from fastapi import FastAPI, Request

# El frontend usa scripts y estilos inline (onclick="...", <style>), por eso 'unsafe-inline'.
# Limita igual todo lo demas: solo recursos propios, fuentes de Google y nada de plugins.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


def add_security_headers(app: FastAPI) -> None:
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        path = request.url.path
        # Swagger (/api/docs) carga sus scripts de un CDN: se lo deja sin CSP
        if not path.startswith(("/api/docs", "/api/openapi")):
            headers["Content-Security-Policy"] = CSP
        # Las respuestas de la API llevan datos personales: que no queden en caches
        if path.startswith("/api/"):
            headers["Cache-Control"] = "no-store"

        proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
        if proto == "https":
            headers["Strict-Transport-Security"] = "max-age=31536000"
        return response
