docker build -t sj-trading-mcp . 
docker run --rm --name sj-trading-mcp -p 127.0.0.1:9090:9090 -v ./config:/app/config:ro -v ./logs:/app/logs sj-trading-mcp