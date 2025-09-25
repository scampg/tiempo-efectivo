#!/bin/bash
# deploy.sh - Script para despliegue en producción

set -e

echo "🚀 Iniciando despliegue en producción..."

# Variables
SERVER_IP="10.30.36.14"

# Verificar que el archivo .env.production existe
if [ ! -f .env ]; then
    echo "❌ Error: .env.production no encontrado"
    echo "💡 Crea el archivo .env.production con las credenciales de producción"
    exit 1
fi

# Usar Docker Compose    
echo "🐳 Deteniendo contenedores existentes..."
docker-compose -f docker-compose.prod.yml down || true

echo "🔨 Construyendo imagen de producción..."
docker-compose -f docker-compose.prod.yml build --no-cache

echo "🚀 Iniciando aplicación..."
docker-compose -f docker-compose.prod.yml up -d

echo "⏳ Esperando que la aplicación esté lista..."
sleep 30

echo "🔍 Verificando estado..."
docker-compose -f docker-compose.prod.yml ps
docker-compose -f docker-compose.prod.yml logs --tail=20


echo "✅ Despliegue completado!"
echo "🌐 Aplicación disponible en: http://${SERVER_IP}:3000"