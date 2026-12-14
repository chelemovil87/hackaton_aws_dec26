<div align="center">

<img src="img/aws-circle.svg" alt="AWS" width="110" height="110" />
&nbsp;&nbsp;&nbsp;&nbsp;
<img src="img/cody-circle.svg" alt="Código Facilito" width="110" height="110" />

# ☁️ CloudPOS

### TPV multi-negocio para hostelería, en tiempo real y desplegado en AWS

*Sala, cocina, barra y caja sincronizadas al instante. Cada negocio ve solo sus datos.*

<br/>

![AWS](https://img.shields.io/badge/AWS-eu--north--1-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_18-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_3.4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
[![GitHub](https://img.shields.io/badge/GitHub-chelemovil87-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/chelemovil87)

### 🚀 [**Probar la demo online → d3q2kpj8jow418.cloudfront.net**](https://d3q2kpj8jow418.cloudfront.net/login)

🎥 **Vídeo de la demo (≤ 5 min):** <!-- PEGA AQUÍ EL ENLACE DEL VÍDEO -->

**Prueba rápida:** entra con `dueno@la-esquina.demo` / `demo1234`, abre dos pestañas (*Comandas* y *Cocina*) y envía un pedido: aparece al instante.

**🏆 Hackathon AWS desde Cero · Código Facilito + AWS · 11–14 de diciembre de 2026**

</div>

<br/>

<p align="center">
  <img src="img/Macbook-Air-.cloudfront.net.png" alt="Panel principal de CloudPOS en un MacBook Air" width="85%" />
</p>

---

## 📑 Índice

- [El problema](#-el-problema)
- [La solución](#-la-solución)
- [Pantallas por dispositivo](#-pantallas-por-dispositivo)
- [Cómo fluye un pedido](#-cómo-fluye-un-pedido)
- [Arquitectura en AWS](#-arquitectura-en-aws)
- [Multi-inquilino y seguridad](#-multi-inquilino-y-seguridad)
- [Dinero, IVA e informes](#-dinero-iva-e-informes)
- [Accesibilidad y compatibilidad con TV](#-accesibilidad-y-compatibilidad-con-tv)
- [Stack tecnológico](#-stack-tecnológico)
- [Estructura del repositorio](#-estructura-del-repositorio)
- [Ejecutarlo en local](#-ejecutarlo-en-local)
- [Desplegar en AWS](#-desplegar-en-aws)
- [Pruebas](#-pruebas)
- [Límites conocidos y siguientes pasos](#-límites-conocidos-y-siguientes-pasos)

---

## 🎯 El problema

En bares, restaurantes y locales *fast-casual* la sala, la cocina, la barra y la caja suelen ir cada una por su lado: comandas en papel, gritos entre barra y cocina, platos que se enfrían esperando a que alguien los vea y cuentas que no se saben hasta el final del día.

## 💡 La solución

**CloudPOS** es una aplicación web (PWA) única que adapta su interfaz al rol y al dispositivo de cada persona del equipo. Cualquier cambio en un pedido se propaga **en vivo por WebSocket** a todas las pantallas, sin recargar.

| | |
|---|---|
| 📱 **Un código, muchas pantallas** | Móvil o tablet para camareros, TV para cocina y barra, ordenador para caja y administración. |
| ⚡ **Tiempo real** | Un camarero envía una ronda y aparece al instante en la TV de cocina o de barra. |
| 🏢 **Multi-inquilino** | Varios negocios en la misma infraestructura, aislados por la propia base de datos. |
| 🧾 **Flujo de servicio real** | Una cuenta por mesa que sigue abierta hasta que se paga, y rondas repartidas por estación. |
| 📊 **Informes** | Ventas, IVA, equipo y cocina, con exportación a CSV. |

---

## 🖥️ Pantallas por dispositivo

Al iniciar sesión, cada negocio muestra sus pantallas como tarjetas con un **código QR**. Basta con escanearlo con el dispositivo correspondiente (por ejemplo, la TV de la cocina) e iniciar sesión.

<table>
  <tr>
    <td width="30%" align="center" valign="top">
      <img src="img/iPhone-15-PRO.cloudfront.net.png" alt="Pantalla de comandas en móvil" width="100%" />
      <br/><sub><b>📱 Comandas</b> · el camarero elige mesa y artículos de la carta desde el móvil o la tablet.</sub>
    </td>
    <td width="70%" align="center" valign="top">
      <img src="img/cocina.png" alt="Pantalla de cocina (KDS)" width="100%" />
      <br/><sub><b>🍳 Cocina</b> · tickets en vivo con mesa, cronómetro y botón «Empezar a preparar». Todo cabe sin scroll en la TV.</sub>
    </td>
  </tr>
</table>

| Pantalla | Dispositivo | Quién la usa | Qué hace |
|---|---|---|---|
| **Comandas** | Móvil / tablet | Camarero | Toma de pedidos por mesa, lista «Para servir». |
| **Cocina** | TV | Cocina | Tickets de la estación `kitchen` y su avance. |
| **Barra** | TV | Barra | Tickets de la estación `bar` (las bebidas van aquí por defecto). |
| **Para servir** | TV de sala | Sala | Lo que ya está listo y espera en la pasada. |
| **Caja** | Ordenador | Cajero | Cuentas abiertas por mesa y cobro. |
| **Equipo** | Cualquiera | Todos | Quién está de turno en sala, cocina, barra y caja. |
| **Informes** | Ordenador | Dueño / admin | Ventas, IVA, rendimiento del equipo y de la cocina. |
| **Administración** | Ordenador | Dueño / admin | Carta, mesas y personal. |

### 👥 Roles

`owner` · `admin` · `waiter` · `kitchen` («Cocina y barra») · `cashier`. Informes y administración son solo para `owner` y `admin`.

---

## 🔄 Cómo fluye un pedido

```mermaid
sequenceDiagram
    autonumber
    participant W as 📱 Camarero
    participant API as ⚙️ API FastAPI
    participant K as 🍳 TV Cocina
    participant B as 🍹 TV Barra
    participant S as 🛎️ TV Para servir
    participant C as 💶 Caja

    W->>API: Envía ronda de la Mesa 3
    API-->>K: Ticket de comida (received)
    API-->>B: Ticket de bebidas (received)
    K->>API: Empezar a preparar (preparing)
    K->>API: Listo (ready)
    API-->>S: Aparece «listo para servir»
    W->>API: Entregado en mesa (delivered)
    C->>API: Cobrar cuenta (paid_at)
    Note over API: La cuenta sigue abierta hasta el pago
```

- Una **cuenta** por mesa, abierta hasta que se **paga**; entregar en mesa no la cierra.
- Cada ronda se divide en **tickets** por estación: `kitchen` o `bar`.
- Estados del ticket: `received → preparing → ready → delivered`.
- Se guarda quién pidió, preparó, dejó listo, entregó y cobró, y de ahí salen los informes.

---

## ☁️ Arquitectura en AWS

El proyecto se despliega con un solo comando. Hay tres variantes según los servicios que permita la cuenta de AWS; la descripción completa está en [`cloudpos/docs/AWS.md`](cloudpos/docs/AWS.md).

### Variante completa (AWS CDK, `eu-north-1`)

```mermaid
flowchart TB
    subgraph Clients["Clientes (PWA)"]
        M["📱 Móvil / tablet"]
        K["📺 TV cocina · barra · sala"]
        C["💻 Caja / administración"]
    end

    subgraph AWS["☁️ AWS"]
        CF["Amazon CloudFront<br/>HTTPS + caché"]
        S3["Amazon S3<br/>Front-end estático"]
        ALB["Application Load Balancer<br/>REST + WebSocket"]
        subgraph ECS["Amazon ECS Fargate"]
            API["FastAPI<br/>+ hub WebSocket"]
        end
        RDS[("Amazon RDS<br/>PostgreSQL 16<br/>Row-Level Security")]
        REDIS[("Amazon ElastiCache<br/>Redis · pub/sub")]
        SM["AWS Secrets Manager"]
        CW["Amazon CloudWatch<br/>Logs"]
    end

    M & K & C -->|HTTPS / WSS| CF
    CF --> S3
    CF --> ALB
    ALB --> API
    API -->|"TLS · rol cloudpos_app"| RDS
    API <-->|"eventos en vivo"| REDIS
    SM -.->|"JWT y credenciales"| API
    API -.->|"registros"| CW
```

### Qué hace cada servicio

| Servicio | Para qué lo usa CloudPOS |
|---|---|
| **CloudFront + S3** | Sirve la PWA por HTTPS y reenvía `/api` y el WebSocket al balanceador |
| **ALB + ECS Fargate** | Dos contenedores FastAPI sin servidores que gestionar |
| **RDS PostgreSQL 16** | Datos con Row-Level Security: la base rechaza datos de otro negocio |
| **ElastiCache Redis** | Pub/sub para repartir los eventos en vivo entre contenedores |
| **Secrets Manager** | Credenciales de la base de datos y clave de sesión |
| **CloudWatch Logs** | Registros de los contenedores |
| **AWS CDK** | Toda la infraestructura como código, con un solo comando |

### Variantes alternativas

| Variante | Servicios | Cuándo usarla |
|---|---|---|
| **CDK completa** (`deploy-cdk.sh`) | CloudFront · S3 · ALB · ECS Fargate · RDS · ElastiCache · Secrets Manager · CloudWatch | **Despliegue principal.** Corre en `eu-north-1`, la única región que permite la cuenta del hackathon. |
| **Lightsail Containers** (`deploy.sh`) | Contenedor único (API + front) + Lightsail Database con HTTPS gestionado | Cuando la organización bloquea CloudFormation, ECS o RDS. |
| **Una sola máquina** (`deploy-vm.sh`) | Instancia Lightsail con Docker Compose, Postgres y Caddy (HTTPS automático) | Plan de reserva si también se bloquean los contenedores. |

> **Nota:** la cuenta del hackathon limita las regiones con una política de organización; CloudFormation solo está permitido en **eu-north-1 (Estocolmo)**.

Opcionalmente, el despliegue continuo puede hacerse con **GitHub Actions** y un rol **OIDC** de IAM, sin claves de acceso guardadas ([`deploy/github-oidc.yaml`](cloudpos/deploy/github-oidc.yaml)).

---

## 🔐 Multi-inquilino y seguridad

- **Una sola base de datos** con `tenant_id` en cada tabla y **Row-Level Security** (`FORCE RLS`).
- La API usa el rol `cloudpos_app`, que no es propietario y no tiene `BYPASSRLS`. **La base rechaza leer o escribir datos de otro negocio aunque el código fallara.**
- Cada endpoint comprueba que el usuario pertenece al negocio de la ruta y que su rol permite la acción.
- Contraseñas con hash, límite de intentos de login, JWT con secreto de ≥ 32 caracteres.
- El WebSocket se autentica con el **primer mensaje**, no por URL, para no filtrar tokens en logs.
- En producción: `ENVIRONMENT=production`, `DEMO_USERS=0` y secretos fuera del repositorio.

---

## 💶 Dinero, IVA e informes

- Importes en **céntimos enteros**; los precios son PVP con **IVA incluido**.
- IVA por artículo: **0, 4, 10 o 21 %** (10 % por defecto). Cada línea guarda el tipo vigente al vender, así que cambiarlo después no altera las ventas pasadas.
- `base = round(bruto × 100 / (100 + tipo))` y `cuota = bruto − base`.
- Informes en `GET /api/t/{t}/reports` y exportación en `/reports/sales.csv` (separador `;`, coma decimal y BOM, listo para Excel).
- Los informes son informativos: todavía **no** hay facturación ni contabilidad fiscal.

---

## ♿ Accesibilidad y compatibilidad con TV

- **WCAG 2.1 AA**: enlace «saltar al contenido», un `h1` por vista, objetivos táctiles ≥ 44 px, foco visible, `aria-pressed` en los chips y tabla oculta con los datos de cada gráfico. Se comprueba con axe-core sin violaciones y sin desbordamiento horizontal a 320 px.
- **TV antiguas**: las pantallas de Cocina, Barra y Para servir usan un CSS escrito a mano (solo flexbox y `em`) y un algoritmo (`tvfit.ts`) que calcula columnas y tamaño de letra para que **todas las comandas quepan sin scroll**. Compilación con `@vitejs/plugin-legacy` (Chrome 53+, Safari 10+, Firefox 60+).
- **Paleta propia** con contraste comprobado: Sandy Brown `#FC9F5B`, Apricot Cream `#FBD1A2`, Vanilla Custard `#ECE4B7`, Pearl Aqua `#7DCFB6`, Emerald `#33CA7F` y verde oscuro `#143A2C`.
- Interfaz en español de España e instalable como **PWA**.

---

## 🧰 Stack tecnológico

| Capa | Tecnología |
|---|---|
| **Frontend** | React 18 · TypeScript · Vite 6 · Tailwind 3.4 · react-router 6 · gráficos SVG propios |
| **Backend** | FastAPI · SQLAlchemy async · Pydantic · WebSocket |
| **Datos** | PostgreSQL 16 (RLS) · Redis (pub/sub en tiempo real) |
| **Infraestructura** | AWS CDK · CloudFront · S3 · ALB · ECS Fargate · RDS · ElastiCache · Secrets Manager · CloudWatch Logs · Lightsail (alternativas) |
| **CI/CD** | GitHub Actions + IAM OIDC (plantilla opcional) |
| **Calidad** | pytest · `tsc --noEmit` · axe-core |

---

## 🗂️ Estructura del repositorio

```text
cloudpos/
├── backend/             FastAPI + SQLAlchemy async + PostgreSQL + Redis
│   ├── app/routers/       auth, admin, orders, team, reports, public, ws
│   ├── app/services.py    lógica compartida (resúmenes, estaciones)
│   ├── app/demo_data.py   generador de ventas de ejemplo
│   ├── db/init/           esquema + RLS + permisos y datos semilla
│   └── tests/             pruebas de API (pytest)
├── frontend/            React + TypeScript + Vite + Tailwind
│   ├── src/pages/         una pantalla por archivo
│   ├── src/components/    layout, gráficos, logo
│   ├── src/lib/           api, auth, WebSocket, tvfit, roles
│   └── src/tv.css         estilos de TV escritos a mano
├── deploy/              CDK, Lightsail, VM, scripts y rol OIDC de GitHub
├── docs/AWS.md          arquitectura y despliegue en detalle
├── docker-compose.yml   Postgres + Redis + API
└── dev.sh               levanta todo en local
img/                   capturas y logos de este README
```

---

## 🚀 Ejecutarlo en local

**Requisitos:** Docker, Node con `pnpm` y Python 3.

```bash
cd cloudpos
./dev.sh               # Postgres + Redis + API en Docker, y el front con pnpm
./dev.sh demo-data     # 90 días de ventas de ejemplo en «La Esquina»
./dev.sh stop          # parar  ·  ./dev.sh reset  para recrear la base
```

Abre <http://localhost:5173>. La API escucha en el puerto `8000`.

**Cuentas de prueba** (solo con `DEMO_USERS=1`, contraseña `demo1234`):

| Negocio | Usuario | Rol |
|---|---|---|
| La Esquina | `dueno@la-esquina.demo` | Propietario |
| La Esquina | `lucia@la-esquina.demo` | Camarera |
| La Esquina | `sergio@la-esquina.demo` | Cocinero |
| La Esquina | `caja@la-esquina.demo` | Caja |
| Burger Norte | `dueno@burger-norte.demo` | Propietario |
| Burger Norte | `carlos@burger-norte.demo` | Camarero |

---

## 🌍 Desplegar en AWS

Requisitos: AWS CLI v2 con sesión iniciada (`aws login`), Docker, Node, pnpm y Python 3.

```bash
cd cloudpos

# Variante completa (CDK) en Estocolmo
AWS_REGION=eu-north-1 ./deploy/deploy-cdk.sh
./deploy/destroy-cdk.sh                 # borra todo

# Variante Lightsail Containers
./deploy/deploy.sh                      # la primera vez tarda 15-20 min
./deploy/destroy.sh

# Variante de una sola máquina
./deploy/deploy-vm.sh
./deploy/destroy-vm.sh
```

El workflow de GitHub Actions (`.github/workflows/deploy-aws.yml`) queda como plantilla; el despliegue verificado es `deploy-cdk.sh`.

---

## ✅ Pruebas

```bash
# Backend (necesita Postgres y Redis en marcha)
cd cloudpos/backend && pip install -r requirements-dev.txt && pytest -q

# Frontend
cd cloudpos/frontend && pnpm install
pnpm exec tsc --noEmit     # tipos
pnpm build                 # compilación de producción
```

La suite cubre permisos por rol, aislamiento entre negocios y los casos felices de cada endpoint.

---

## 🚧 Límites conocidos y siguientes pasos

- Probado en televisores reales; verificado en navegador y con el algoritmo de ajuste (`tvfit.ts`).
- La PWA es instalable, pero **no funciona sin conexión a propósito**: los datos tienen que ir en vivo.
- En Lightsail el tiempo real usa un hub en memoria con un solo contenedor; para escalar a varios nodos hace falta Redis, que ya usa la variante CDK.
- **Ideas pendientes:** anular o corregir rondas, pasar una cuenta de mesa, dividir la cuenta, cierre de caja diario, facturas y contabilidad fiscal.

---

<div align="center">

Hecho con ☕ y mucha prisa durante el **Hackathon AWS desde Cero**

👤 **Autor:** Jose E. Rodriguez Fernandez · [@chelemovil87](https://github.com/chelemovil87)

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Jose_Eduardo_Rodríguez-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/jose-eduardo-rodriguez-fernandez/)

<img src="img/cody-circle.svg" alt="Cody" width="64" height="64" />

</div>
