#  CloudPOS Multi-Tenant — Sistema TPV y Gestión de Comandas en Tiempo Real

> **Proyecto desarrollado para el Hackathon AWS desde Cero (Código Facilito + AWS) — Diciembre 2026.**

**CloudPOS Multi-Tenant** es una plataforma modular de Punto de Venta (TPV/POS) y gestión operativa para el sector de la hostelería y comida rápida. Permite a múltiples empresas o restaurantes operar de forma aislada bajo una misma infraestructura en la nube, sincronizando en tiempo real comandas móviles, pantallas de cocina (KDS), monitores de espera para clientes y caja registradora con arqueo en vivo.

---

##  Problema y Solución

En entornos de alta rotación (restaurantes, cafeterías y cadenas *fast-casual*), la desconexión entre sala, cocina y caja genera cuellos de botella, errores en comandas y falta de visibilidad financiera al instante.

**Nuestra solución** centraliza toda la operación en una única aplicación web modular (PWA) respaldada por una arquitectura orientada a eventos en **AWS**:
* **Un solo código, múltiples interfaces:** Vistas adaptadas por rol y dispositivo (móvil/tablet para comandas, TV para cocina/turnos y escritorio/tablet para caja).
* **Sincronización instantánea:** Cualquier cambio de estado en un pedido actualiza automáticamente todas las pantallas conectadas sin necesidad de recargar.
* **Aislamiento Multi-Inquilino (Multi-Tenant):** Cada empresa cuenta con sus propios menús, mesas, pedidos y contabilidad aislados a nivel de esquema en PostgreSQL.

---

##  Arquitectura en AWS

La infraestructura está diseñada para minimizar la latencia en la comunicación en tiempo real, desacoplar el procesamiento de eventos y garantizar el aislamiento de datos por cliente.

```mermaid
flowchart TB
    subgraph Clients[" Clientes Front-End (Web App Modular / PWA)"]
        M[" Móvil / Tablet\n(Toma de Comandas y Mesas)"]
        K[" Pantalla Cocina / TV\n(KDS y Turnos de Espera)"]
        C[" Caja Registradora\n(Cobros y Arqueo en Vivo)"]
    end

    subgraph AWS[" Nube AWS"]
        AMP[" AWS Amplify\n(Hosting Front-End SPA)"]
        APIGW[" Amazon API Gateway / ALB\n(REST API + WebSockets)"]
        APP[" Backend FastAPI\n(AWS App Runner / ECS Fargate)"]
        
        subgraph Events[" Mensajería y Tiempo Real"]
            SNS["Amazon SNS / SQS\n(Cola de Eventos de Pedidos)"]
            REDIS["Amazon ElastiCache (Redis)\n(Pub/Sub para WebSockets)"]
        end

        RDS[(" Amazon RDS (PostgreSQL)\nAislamiento por Esquema (Multi-Tenant)")]
    end

    M & K & C <-->|"HTTPS / WSS"| APIGW
    M & K & C -.->|"Carga de interfaz"| AMP
    APIGW <--> APP
    APP <-->|"Consultas por tenant_schema"| RDS
    APP -->|"Publica cambio de estado"| SNS
    SNS -->|"Notifica eventos"| REDIS
    REDIS -->|"Push en tiempo real"| APP