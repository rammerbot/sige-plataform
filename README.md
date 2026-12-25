# SIGE – Sistema Integral de Gestión Empresarial

**Producto SaaS multiempresa y multisucursal**  
**Familia RammerBot** | Mercado inicial: Venezuela

---

## Descripción

SIGE es una plataforma ERP/SaaS diseñada para concentrar, conectar y automatizar las operaciones administrativas, comerciales, financieras y logísticas de empresas. 

Permite a un empresario controlar completamente su negocio (una o varias sucursales) desde una única plataforma, con información confiable y actualizada en tiempo real sobre inventario, ventas, finanzas, clientes, proveedores y rentabilidad.

**Referencia funcional**: Fina Partner (solución independiente, arquitectura y base de datos diseñadas desde cero).

**Stack tecnológico oficial**:
- **Backend**: Python + Django + Django REST Framework
- **Base de datos**: PostgreSQL
- **Frontend**: Next.js + React + TypeScript + Tailwind CSS
- **Procesamiento asíncrono**: Celery + Redis
- **Infraestructura**: Docker + Nginx + Ubuntu Server
- **Monedas**: VES y USD (arquitectura multimoneda extensible)
- **Idioma**: Español

---

## Identidad visual (RammerBot)

- **Color primario**: `#EF7522` (naranja corporativo)
- **Texto**: `#20272B`
- **Estilo**: Minimalista, limpio, profesional
- **Logo**: Variante del logo RammerBot con identificador SIGE

---

## Estructura del repositorio

```
sige-platform/
├── backend/                 # Django + DRF (monolito modular)
├── frontend/                # Next.js + React + TypeScript
├── docker/                  # Dockerfiles y configs
├── docs/                    # Documentación técnica
├── scripts/                 # Scripts de utilidad
├── docker-compose.yml       # Desarrollo
├── docker-compose.prod.yml  # Producción
└── README.md
```

### Backend – Aplicaciones Django (dominios)

```
apps/
├── core/
├── tenants/
├── subscriptions/
├── accounts/
├── permissions/
├── companies/
├── branches/
├── warehouses/
├── customers/
├── suppliers/
├── catalog/
├── inventory/
├── purchasing/
├── sales/
├── pos/
├── invoicing/
├── taxes/
├── cash_registers/
├── treasury/
├── receivables/
├── payables/
├── expenses/
├── commissions/
├── production/
├── currencies/
├── reports/
├── analytics/
├── marketing/
├── integrations/
├── notifications/
├── imports/
├── audit/
└── support/
```

---

## Plan de desarrollo por fases (según especificación)

| Fase | Alcance |
|------|---------|
| 1 | Análisis, arquitectura, ER, prototipo UI, matriz de permisos |
| 2 | Núcleo empresarial (tenants, empresas, sucursales, usuarios, roles, suscripciones) |
| 3 | Catálogo e inventario (productos, variantes, kardex, transferencias, inventarios físicos) |
| 4 | Compras y proveedores |
| 5 | Ventas, clientes, CRM, POS |
| 6 | Finanzas (cajas, tesorería, CxC, CxP, gastos, multimoneda) |
| 7 | Facturación y motor fiscal (preparado para Providencia SNAT/2026/00093) |
| 8 | Reportes y dashboard gerencial |
| 9 | Módulos especializados (recetas, producción, restaurantes, servicios, marketing, IA) |
| 10 | Estabilización, seguridad, despliegue y producción |

---

## Reglas de negocio críticas (RB-001 a RB-018)

El sistema debe cumplir obligatoriamente las 18 reglas de negocio definidas en el documento de especificación (aislamiento multiempresa, transacciones atómicas, inmutabilidad de documentos fiscales, historial de costos y tasas, etc.).

---

## Criterios de aceptación

El proyecto se considerará funcional cuando se cumplan los 20 criterios de aceptación (CA-01 a CA-20) establecidos en la especificación técnica.

---

## Cómo levantar el entorno de desarrollo

```bash
# Clonar / descomprimir
cd sige-platform

# Copiar variables de entorno
cp .env.example .env

# Levantar servicios
docker compose up -d --build

# Backend
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

---

## Documentación adicional

- `docs/ARCHITECTURE.md` – Arquitectura técnica
- `docs/DATABASE.md` – Modelo de datos y tablas principales
- `docs/BUSINESS_RULES.md` – Reglas de negocio críticas
- `docs/FISCAL.md` – Motor fiscal y normativa venezolana
- `docs/API.md` – Documentación de la API (generada con drf-spectacular)

---

**Estado actual**: Fase 4 (Compras y proveedores) implementada — proveedores, OC, recepciones→inventario, facturas.  
**Propietario de producto**: Familia RammerBot  
**Desarrollado por**: NovaCode Solutions (equipo de desarrollo asignado)

---

## Fase 4 – Compras y proveedores (implementado)

Según especificación §§7 y 10:

- Proveedores, contactos, documentos, productos asociados
- Órdenes de compra (estados: borrador→aprobada→enviada→parcial/recibida)
- Recepciones totales/parciales → kardex automático (CA-04)
- Facturas de proveedor (contado/crédito)
- Costos adicionales (flete, seguro, aduanas…)
- API: `/api/v1/suppliers/`, `/api/v1/purchasing/orders|receipts|invoices/`
- Tests: `tests/test_purchasing.py`

## Fase 3 – Catálogo e inventario (implementado)

Según especificación §§8–9 y tablas E/F del diseño de BD:

- Categorías jerárquicas, marcas, unidades y conversiones
- Productos (físico, servicio, combo, receta, fabricado, no inventariable) + variantes
- Listas de precios, canales y precios por canal
- `StockBalance` (físico, reservado, disponible, tránsito, dañado, cuarentena)
- Documentos de inventario + kardex (`StockMovement`) inmutable
- `InventoryService`: entradas/salidas atómicas, promedio ponderado, sin float
- Transferencias (RB-012), alertas de stock mínimo/agotado
- API: `/api/v1/catalog/*`, `/api/v1/inventory/*`
- Tests: `tests/test_inventory.py`

## Fase 2 – Núcleo empresarial (implementado)

- Custom User (`accounts.User`) con email como identificador
- Tenant, Plan, PlanFeature, Subscription
- Company + CompanySettings
- Branch + Warehouse
- Role, Permission, UserMembership, UserBranchAccess
- Middleware `TenantContextMiddleware` (cabeceras X-Tenant-ID / X-Company-ID / X-Branch-ID)
- Auth JWT: `POST /api/v1/auth/login/`, `POST /api/v1/auth/refresh/`, `GET /api/v1/auth/me/`
- Endpoints de lectura: tenants, companies, branches
- Tests de aislamiento multiempresa (`tests/test_isolation.py`)
- Comando `python manage.py seed_demo`

```bash
# Tras levantar Docker y migrar:
docker compose exec backend python manage.py seed_demo
docker compose exec backend pytest tests/ -v
```


© 2026 RammerBot / SIGE. Todos los derechos reservados.


## Documentación

Índice completo en [docs/README.md](docs/README.md).

Inicio rápido: [docs/INSTALL.md](docs/INSTALL.md) · Producción: [docs/DEPLOY.md](docs/DEPLOY.md) · API: [docs/API.md](docs/API.md)
