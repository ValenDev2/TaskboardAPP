# Seguridad

Qué protege TaskHUD, cómo, y qué queda fuera. Todo está probado en `tests/test_security.py`.

## Qué hace

| Riesgo | Medida | Dónde |
| --- | --- | --- |
| Contraseñas filtradas | Solo se guarda el hash bcrypt (nunca la contraseña). Mínimo 8 caracteres | `server/auth.py`, `schemas/user.py` |
| Adivinar una contraseña | 5 intentos fallidos cada 15 min por IP + cuenta; después responde `429` con `Retry-After` | `server/ratelimit.py` |
| Probar muchas cuentas | 20 intentos fallidos cada 15 min por IP | `server/ratelimit.py` |
| Spam de registros | 10 registros por hora por IP | `server/ratelimit.py` |
| Averiguar qué cuentas existen | El login responde lo mismo (y tarda lo mismo: se hace un bcrypt de relleno) para usuario inexistente y contraseña incorrecta | `server/routers/auth.py` |
| Tokens falsificados | La app **no arranca** con una base real (no SQLite) si `SECRET_KEY` es la de desarrollo o tiene menos de 32 caracteres | `server/config.py` |
| Clickjacking | `X-Frame-Options: DENY` y `frame-ancestors 'none'` | `server/security_headers.py` |
| Inyección de scripts / recursos ajenos | `Content-Security-Policy`: solo recursos propios y fuentes de Google; sin plugins | `server/security_headers.py` |
| Adivinar tipos de archivo | `X-Content-Type-Options: nosniff` | `server/security_headers.py` |
| Conexiones sin cifrar | `Strict-Transport-Security` cuando la conexión es HTTPS | `server/security_headers.py` |
| Datos personales en cachés | `Cache-Control: no-store` en toda la API | `server/security_headers.py` |
| XSS en lo que escriben los usuarios | El frontend escapa títulos, descripciones y comentarios antes de mostrarlos (hay un test E2E con HTML en un comentario) | `web/js/*.js` |
| Acceso a proyectos ajenos | Cada endpoint comprueba la membresía en el servidor; un ajeno recibe 404 | `server/routers/` |

## El límite por IP y Render

El límite de intentos necesita saber **quién** llama. Detrás de Render, la IP de la conexión
es la del proxy (igual para todos) y `X-Forwarded-For` trae IPs de Cloudflare y del proxy, no la
del cliente. Si el límite usara esas IPs, los intentos fallidos de cualquiera bloquearían a todos.

Por eso la variable `CLIENT_IP_HEADER`: con `True-Client-IP` (la cabecera que fija Cloudflare en
Render y el cliente no puede falsificar) el límite distingue personas de verdad.

Cómo comprobarlo en producción: hacer 5 logins fallidos con una cuenta de prueba desde la PC (el
sexto da `429`) y desde otra red (el celular con datos) entrar con esa misma cuenta. Si entra, el
límite separa por persona. Si también da `429`, `CLIENT_IP_HEADER` no está bien configurada.

Las conexiones directas desde la propia máquina (`127.0.0.1`, sin proxy) no tienen límite: así
desarrollo y los tests E2E no se bloquean a sí mismos.

## Qué NO cubre (límites conocidos)

- **Contadores en memoria:** valen para una sola instancia (Render free corre una). Con varias
  instancias habría que moverlos a Redis.
- **Ataque distribuido:** probar una misma cuenta desde muchas IPs distintas no lo frena el
  límite por IP + cuenta. Para eso harían falta bloqueo por cuenta, CAPTCHA o autenticación en
  dos pasos.
- **Token en `localStorage`:** si hubiera una falla XSS, un script podría leerlo. La CSP y el
  escapado lo reducen, pero la CSP necesita `'unsafe-inline'` porque el frontend usa `onclick`
  y estilos en línea. El paso siguiente sería mover esos manejadores a archivos `.js` y sacar
  `'unsafe-inline'`.
- **Sesiones de 7 días** y sin forma de cerrarlas desde el servidor (no hay lista de tokens
  revocados). Cambiar `SECRET_KEY` cierra todas las sesiones.
- **El registro revela si un email ya existe** ("El email ya está registrado"). Es una decisión
  de usabilidad; el login sí evita dar esa pista.
- **No hay verificación de email ni recuperación de contraseña** todavía (dependen del servicio
  de correo, que es la tanda siguiente).
