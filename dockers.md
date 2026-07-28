Parar iniciar
cd E:\CODE\AUDITORIA_CONTINUA
docker compose up --build -d backend frontend
start http://localhost:3000
start http://localhost:8000/docs

Para apagar
docker compose down


Para diagnosticar
docker compose ps
docker compose logs --tail=100 backend
docker compose logs --tail=100 frontend
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health | Select-Object -ExpandProperty Content
(Invoke-WebRequest -UseBasicParsing http://localhost:8000/docs).StatusCode
(Invoke-WebRequest -UseBasicParsing http://localhost:3000).Content
docker compose config

