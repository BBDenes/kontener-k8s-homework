# Helm Chart

Nginx + Python backend webalkalmazás, Helm.

## Telepítés és frissítés
```bash
helm upgrade --install dggdb5hw ./helm/dggdb5hw --namespace dggdb5 --create-namespace
```

vagy
```bash
chmod +x deploy.sh
./deploy.sh
```

## Főbb konfigurálható paraméterek (`values.yaml`)
- `python.image.repository` / `python.image.tag` (alapértelmezett: `1.0`)
- `python.replicas`, `python.resources`, `python.service.port` (`8080`)
- `hpa.minReplicas` (`2`), `hpa.maxReplicas` (`5`), `hpa.targetCPUUtilizationPercentage` (`50`)
- `nginx.replicas`, `nginx.service.nodePort` (`32676`), `nginx.resources`, `nginx.htmlTitle`
- `loadGenerator.replicas`, `loadGenerator.resources`, `loadGenerator.config.*`

## Eltávolítás
```bash
helm uninstall dggdb5hw -n dggdb5
```
