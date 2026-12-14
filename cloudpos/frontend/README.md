# CloudPOS: frontend

App web (React + TypeScript + Tailwind) con una pantalla por rol y dispositivo. Habla con la API de `../backend` y con su WebSocket.

## Arrancar

```bash
pnpm install
pnpm dev
```

Abre `http://localhost:5173`. La API se busca en el puerto 8000 del mismo equipo (así también funciona desde el móvil usando la IP de tu equipo). En producción define `VITE_API_URL` (ver `.env.example`).
En desarrollo la pantalla de acceso muestra botones con cuentas de prueba (contraseña `demo1234`); no aparecen en `pnpm build`.

> El repo no incluye lockfile; tu pnpm lo genera en el primer `pnpm install`. (pnpm 11 rechaza paquetes publicados hace menos de un día; si lo viera en un lockfile, `dev.sh` lo regenera.)

## Acceso y permisos

Hay registro (crea un negocio y su propietario) y acceso con correo y contraseña. Cada cuenta pertenece a un negocio con un rol; la pantalla de inicio y el menú solo muestran lo que ese rol puede abrir, y las rutas no permitidas redirigen. **La seguridad real la impone el servidor**: aunque alguien manipulara el frontend, la API rechaza lo que su rol no permite.

| Pantalla | Ruta | Propietario / admin | Camarero | Cocina | Caja |
|---|---|:-:|:-:|:-:|:-:|
| Comandas (móvil) | `/t/:negocio/pos/orders` | ✓ | ✓ | | ✓ |
| Cocina (TV) | `/t/:negocio/pos/kds` | ✓ | | ✓ | |
| Turnos (clientes) | `/t/:negocio/pos/queue` | ✓ | ✓ | ✓ | ✓ |
| Caja y arqueo | `/t/:negocio/pos/cashier` | ✓ | | | ✓ |
| Equipo (quién está dónde) | `/t/:negocio/team` | ✓ | ✓ | ✓ | ✓ |
| Administración | `/t/:negocio/admin` | ✓ | | | |

La televisión de la cocina o la de turnos se abre con su QR y se inicia sesión una vez con una cuenta de cocina; la sesión queda guardada en ese dispositivo.

En **Equipo** cada persona ficha dónde está (sala, cocina, caja, descanso o fuera) y todos ven el tablero, que se refresca solo; propietario y administradores pueden mover a cualquiera.

El panel de administración permite gestionar la **carta** (alta, precio, categoría, disponible/agotado, borrado), las **mesas**, el **equipo** (crear cuentas, cambiar rol, quitar acceso), los **fichajes** (historial y horas por persona, sin contar descansos) y el nombre del negocio.

## Diseño, televisiones y accesibilidad

**Paleta** (tokens en `tailwind.config.js`): Sandy Brown `#FC9F5B` (acción principal), Apricot Cream `#FBD1A2`, Vanilla Custard `#ECE4B7` (zonas destacadas), Pearl Aqua `#7DCFB6` y Emerald `#33CA7F`. Son tonos pastel: ninguno da 4,5:1 con texto blanco, así que se usan como fondo con texto oscuro o de forma decorativa (puntos de estado, acentos). Para barras, texto y estados hay tonos derivados del esmeralda que sí cumplen WCAG 2.1 AA:

| Combinación | Contraste |
|---|---|
| Tinta `#1B2A22` sobre fondo `#F6F1D9` | 13,2:1 |
| Tinta sobre botón principal Sandy Brown `#FC9F5B` | 7,3:1 |
| Texto secundario `#4B5B51` sobre fondo / sobre crema | 6,4 / 5,6:1 |
| Crema `#ECE4B7` sobre barra `#143A2C` | 9,8:1 |
| Blanco sobre "en preparación" `#1E7A4E` / "listo" `#1A6B45` | 5,3 / 6,5:1 |
| Blanco sobre "retrasado" `#A4372A` | 6,4:1 |
| Apricot `#FBD1A2` / crema sobre fondo de TV `#0E2A20` | 10,8 / 11,9:1 |
| Borde de controles `#6B7C70` sobre fondo | 3,9:1 (mínimo exigido 3:1) |

**Logo**: nube con un ticket (`public/icons/logo.svg`, componente `LogoMark`), en Pearl Aqua, Vanilla y Sandy Brown sobre esmeralda oscuro. Iconos PWA en `public/icons` y `manifest.webmanifest`.

**Flujo de servicio**: la mesa pide por rondas y su cuenta sigue abierta hasta cobrarla. Comandas muestra la cuenta de cada mesa y marca las que están abiertas; cada ronda llega a la pantalla de **Cocina** (`/pos/kds`) y a la de **Barra** (`/pos/bar`) solo con lo suyo; **Para servir** (`/pos/queue`) y la pestaña del mismo nombre en Comandas enseñan lo que ya está listo; **Caja** cobra una cuenta por mesa con todas sus rondas.

**Informes** (`/t/…/reports`, solo propietario y administrador): periodos predefinidos o a medida, KPIs con variación frente al periodo anterior, frases destacadas, gráficos SVG propios (cada gráfico lleva una tabla oculta con los mismos datos para lectores de pantalla), rankings de productos, camareros, cocina/barra y mesas, descarga CSV e impresión.

**Dos capas de estilos según el dispositivo**
- Móvil, tablet y caja (Tailwind, `src/index.css`): moderno y con más funciones visuales.
- Televisiones (cocina y turnos, `src/tv.css`): CSS escrito a mano y conservador, sin `grid`, `gap`, `clamp()`, `var()`, `inset`, `aspect-ratio`, `dvh` ni `:focus-visible`; solo flexbox y márgenes, todo en `em` y escalado desde `font-size: 1.7vw`, para que se vea igual en 1280×720 y 1920×1080. Si tocas ese archivo, mantén esas reglas.
- La cocina es un lienzo: `src/lib/tvfit.ts` calcula en JavaScript cuántas columnas y qué tamaño de letra hacen falta para que todas las comandas quepan sin scroll (se recalcula al llegar pedidos y al cambiar el tamaño de la ventana). Con pocas comandas el ticket tiene un ancho máximo y la letra un tope, para que no se vea gigante; con muchas se reduce hasta un mínimo (9 px) y, solo entonces, aparece scroll. Verificado sin desbordamiento hasta 12 comandas en 1024×576 y hasta ~28 en 1920×1080 y 4K.
- Tailwind está en la v3.4 (no la v4) a propósito: la v4 genera CSS moderno (`@layer`, `oklch`...) que los navegadores antiguos descartan por completo.
- Compilación: `@vitejs/plugin-legacy` genera un único paquete compatible con Chrome 53+, Safari 10+ y Firefox 60+ (con polyfills), `build.cssTarget` en `chrome53` y autoprefixer. El CSS va incluido en el paquete JS.
- Fuentes autoalojadas (`@fontsource`), sin Google Fonts: funcionan sin salida a internet y sin parpadeo.

**Accesibilidad (WCAG 2.1 AA)**: enlace "Saltar al contenido", `h1` por pantalla, título de documento por ruta, foco visible con doble anillo, objetivos táctiles ≥ 44 px, estados siempre con texto además de color, grupos de botones con `aria-pressed`, `role="alert"` en errores, `aria-live` en la cola, `prefers-reduced-motion`, sin desbordamiento horizontal a 320 px y confirmación antes de cobrar.

**Cómo se ha comprobado** (todo sobre el build de producción): axe-core con etiquetas `wcag2a/wcag2aa/wcag21a/wcag21aa` en login, inicio, comandas (390 y 820 px), caja, cocina, turnos, equipo y administración: 0 violaciones; el paquete se analiza como ES2015; `doiuse` sobre `tv.css` con `chrome 53, safari 10, firefox 60` solo avisa de `text-decoration` y `overflow` (falsos positivos; no se usan valores nuevos). **Limitación honesta**: no se ha probado en el motor real de una TV concreta (Tizen, webOS...). Antes de la demo, abre las dos pantallas de TV en la que vayas a usar; si alguna se queda sin estilos, el sitio donde mirar es `src/tv.css`.

## Cómo está organizado

- `src/lib/api.ts`: cliente REST con el token. `src/lib/auth.tsx`: sesión.
- `src/lib/live.ts`: pedidos en tiempo real (WebSocket con reconexión y `ping`) y acciones (crear, cambiar estado, cobrar).
- `src/lib/roles.ts`: tabla de permisos por pantalla (la misma que `backend/app/deps.py`).
- `src/components/TenantLayout.tsx`: exige sesión y pertenencia, carga la configuración del negocio y aplica los permisos.

## Despliegue en AWS Amplify

Regla de reescritura (tipo 200) para que las rutas de React Router funcionen al recargar:

- Origen: `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>`
- Destino: `/index.html`

Build: `pnpm install --frozen-lockfile` y `pnpm build`; directorio de salida `dist`. Define la variable `VITE_API_URL` con la URL pública de la API.

## Nota de seguridad

El token de sesión se guarda en `localStorage`, lo habitual en una SPA sencilla pero expuesto si hubiera una vulnerabilidad XSS. React escapa el contenido por defecto y no se usa HTML sin sanear.
