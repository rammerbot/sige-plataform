#!/bin/bash
echo "Deteniendo contenedores..."
docker compose down

echo "Eliminando volumen de PostgreSQL (¡borra los datos!)..."
docker volume rm sige-platform_postgres_data 2>/dev/null || true

echo "Levantando de nuevo..."
docker compose up -d --build

echo "Esperando a que PostgreSQL esté listo..."
sleep 15

echo "Estado de los contenedores:"
docker compose ps
