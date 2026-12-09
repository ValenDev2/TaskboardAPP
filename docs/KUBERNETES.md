# TaskHUD en Kubernetes

TaskHUD se despliega en producción en Render. Estos manifiestos muestran cómo correría
en un clúster de Kubernetes; se prueban en cada push con un clúster [kind](https://kind.sigs.k8s.io/)
dentro de GitHub Actions (job `kubernetes`).

## Estructura

```
k8s/
├── base/                  # lo común a cualquier clúster
│   ├── deployment.yaml    # 2 réplicas, sondas, límites, contexto de seguridad
│   ├── service.yaml       # ClusterIP
│   ├── pdb.yaml           # siempre queda al menos 1 pod disponible
│   └── kustomization.yaml # ConfigMap generado
├── overlays/local/        # kind: agrega namespace, PostgreSQL y secretos de desarrollo
└── smoke-test.sh          # registro, login, crear proyecto y leerlo
```

La base no incluye base de datos ni secretos: cada entorno aporta los suyos. Un overlay
de producción usaría una base administrada (Neon) y secretos creados fuera del repositorio.

## Decisiones

- **Sondas sobre `/healthz`**: `startupProbe` da hasta 60 s para el primer arranque (migraciones);
  `readinessProbe` saca al pod del tráfico; `livenessProbe` lo reinicia si se cuelga.
- **Actualización gradual** con `maxUnavailable: 0`: nunca hay menos pods atendiendo de los pedidos.
- **Seguridad**: corre como usuario 1000, sin root, sin escalada de privilegios, todas las
  capabilities fuera y sistema de archivos de solo lectura (solo `/tmp` es escribible).
- **Migraciones con varias réplicas**: al arrancar, cada pod ejecuta Alembic. Un candado
  consultivo de PostgreSQL (`pg_advisory_lock`) hace que solo uno migre a la vez; los demás esperan
  y encuentran la base ya actualizada. Hay un test que lo reproduce con 4 hilos
  (`test_varias_replicas_pueden_migrar_a_la_vez`).
- **PostgreSQL como StatefulSet** con volumen persistente. Un `initContainer` hace que la app
  espere a que la base acepte conexiones.
- **Secretos del overlay local**: son valores inventados solo para desarrollo.

## Probarlo en tu máquina

Necesitás Docker, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) y kubectl.

```bash
docker build -t taskhud:local .
kind create cluster --name taskhud
kind load docker-image taskhud:local --name taskhud
kubectl apply -k k8s/overlays/local
kubectl -n taskhud rollout status deployment/taskhud
kubectl -n taskhud port-forward svc/taskhud 8080:80   # abrir http://localhost:8080
```

Para borrar todo: `kind delete cluster --name taskhud`.

Prueba automática: `bash k8s/smoke-test.sh`.
