# 1. Application overview

Az alkalmazásnak 2 fő, beszédes nevű komponense van, az `nginx-frontend` és a `python-backend`. Mindkettőhöz tartozik egy service. Az nginx podnak 1 replikája lesz, a python backendnek pedig 2-5, amit egy `hpa` vezérel, 50%-os CPU targettel. A python backend szerepe kettős, ugyanaz az image lát el 2 feladatot is: az egyik egy sima backend, ami a beérkező kérések hatására ad vissza egy választ, a másik a `load-generator` mód, ahol egy hosszabb számítási műveletet szimulálunk. Ezt az `APP_MODE` környezeti változó értékével lehet beállítani (`server` a sima backend funkcióhoz, `load-generator` a terhelésszimuláláshoz).
A terhelésszimulátor külön podban fut, de ugyanarról az image-ről, mint a `server`.

# 2. Architecture

Az app komponensei és a köztük lévő kommunikáció mermaid-diagramon:

```mermaid
flowchart TD
    Client["Browser / HTTP Client"]

    subgraph NS["dggdb5 névtér"]
        direction TB

        subgraph FE["Frontend"]
            NginxSvc["Service: nginx-frontend (32676 -> 80)"]
            NginxPod["Deployment: nginx-frontend (1 replica, Port 80)"]
            NginxCM["ConfigMap: nginx-config (nginx.conf, index.html)"]
        end

        subgraph BE["Backend"]
            PySvc["Service: python-backend (8080 -> 5000)"]
            PyPods["Deployment: python-backend (2-5 replicas, APP_MODE=server)"]
            HPA["HPA: python-hpa (min: 2, max: 5, CPU target: 50%)"]
        end

        subgraph LG["Load Generator (ugyanaz a docker image)"]
            LoadPod["Deployment: python-load-generator (1 replica, APP_MODE=load-generator)"]
            LoadCM["ConfigMap: load-generator-config (BACKEND_URL, interval, duration, concurrency)"]
        end

        NginxSvc -->|"HTTP :80"| NginxPod
        NginxCM -.->|"volumeMount"| NginxPod
        NginxPod -->|"Reverse proxy /api/*, /health (K8s DNS)"| PySvc
        PySvc -->|"Load-balanced HTTP :5000"| PyPods
        HPA -.->|"Autoscales 2-5 replicas"| PyPods
        LoadCM -.->|"envFrom"| LoadPod
        LoadPod -->|"Direct GET /api/compute"| PySvc
    end

    Client -->|"External HTTP :32676"| NginxSvc

    style Client fill:#eff6ff,stroke:#2563eb,color:#1e3a8a
    style NginxSvc fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    style NginxPod fill:#ffffff,stroke:#0284c7,color:#0369a1
    style NginxCM fill:#f0fdfa,stroke:#0d9488,color:#115e59
    style PySvc fill:#dcfce7,stroke:#059669,color:#065f46
    style PyPods fill:#ffffff,stroke:#059669,color:#065f46
    style HPA fill:#fef3c7,stroke:#d97706,color:#92400e
    style LoadPod fill:#fff7ed,stroke:#ea580c,color:#9a3412
    style LoadCM fill:#fff7ed,stroke:#ea580c,color:#9a3412
```

A portok kiosztása:
- `8080`: A `python-backend` internal portja
- `32676`: A klaszter felé ezen a porton keresztül várja a beérkező kéréseket

# 3. Docker image creation

A Python docker image készítését a következőképpen végeztem el:
- Dockerfile készítése
- Image feltöltése Docker Hubra (a Docker alapok feladathoz hasonlóan)

A kész Dockerfile a `python-app` mappában:

```dockerfile
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 5000
CMD ["python", "app.py"]
```

Ez egy alap python image-t vesz, majd a `requirements.txt`-ből feltelepíti az `app.py`-hoz szükséges függőségeket, majd lefuttatja a python fájlt.

Ezt az image-t töltöttem fel Docker Hubra. Ezt a lépést saját környezetben végeztem el, mivel a klaszteren nem volt elérhető a docker, viszont a Dockerfile megtalálható a klaszteren.

```bash
root@Container-playground:~/ajanlottjegy# docker login
Authenticating with existing credentials... [Username: bbdenes]

i Info → To login with a different account, run 'docker logout' followed by 'docker login'

Login Succeeded
root@Container-playground:~/ajanlottjegy# docker build -t bbdenes/python-homework:1.0 .
.
.
.
root@Container-playground:~/ajanlottjegy# docker push bbdenes/python-homework:1.0
The push refers to repository [docker.io/bbdenes/python-homework]
ac4f3e55c849: Pushed
44136fa355b3: Pushed
40748add9f4f: Pushed
27d606714412: Pushed
03bf319e97a9: Pushed
92af0f9faca5: Pushed
7cb68d39cd28: Pushed
4fb3859098e1: Pushed
69077ef2b8be: Pushed
24ef24366fc1: Pushed
1.0: digest: sha256:4ba0a90f7cb15d035fdbd2f502d6a99e21d66b74845fba39ca4e61f91dc1e3ba size: 856
```

# 4. Kubernetes deployment

A kubernetes manifest fájlokat a `k8s` mappában hoztam létre. 0. lépésként elkészítettem a kubernetes névteremet:

```bash
kubectl create ns dggdb5
```

Az indításhoz a következő parancsot kell kiadni:

```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ kubectl apply -f k8s/
configmap/load-generator-config unchanged
deployment.apps/python-load-generator unchanged
configmap/nginx-config unchanged
deployment.apps/nginx-frontend unchanged
service/nginx-frontend unchanged
deployment.apps/python-backend unchanged
horizontalpodautoscaler.autoscaling/python-hpa unchanged
service/python-backend created
kube@jump:~/work/dggdb5/ajanlottjegy-hw$
```

(az első próbálkozás kudarcba fulladt, ezért `unchanged` a legtöbb config)

Ezután lekérdeztem a podok állapotát:

```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ kubectl get po -n dggdb5
NAME                                     READY   STATUS    RESTARTS       AGE
nginx-frontend-579b5c47f6-ntkz2          1/1     Running   3 (3m2s ago)   3m25s
python-backend-964fd75b5-56rr9           1/1     Running   0              3m24s
python-backend-964fd75b5-hphgt           1/1     Running   0              2m9s
python-backend-964fd75b5-kw4g5           1/1     Running   0              2m24s
python-backend-964fd75b5-lql7s           1/1     Running   0              2m24s
python-backend-964fd75b5-xd76b           1/1     Running   0              3m24s
python-load-generator-58d87c786f-tqzgr   1/1     Running   0              3m25s
```

# 5. Load generation

A `load-generator` konfigurációját a `load-generator-configmap.yaml` fájl tartalmazza:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: load-generator-config
  namespace: dggdb5
data:
  BACKEND_URL: "http://python-backend:8080"
  REQUEST_INTERVAL: "1"
  COMPUTE_DURATION: "5"
  CONCURRENT_REQUESTS: "3"
```

A konfiguráció fontosabb sorai:
- `kind: ConfigMap`: Megmondja a kubernetesnek, milyen típusú yaml fájlról van szó
- `namespace: dggdb5`: Kijelöli melyik névtérre vonatkozzon
- `BACKEND_URL`: A python backend címe, pontosabban a service neve, mivel a kubernetes CoreDNS úgyis feloldja a service belső IP címére
- `REQUEST_INTERVAL`: Megadja milyen időközönként (másodpercben) küld kérést a backend felé
- `COMPUTE_DURATION`: Megadja hány másodpercig számolja a prímszámokat a backend egy hívásnál (felső limitje 15)
- `CONCURRENT_REQUESTS`: Hány párhuzamos **kérést** indítson el egy batch-ben

A kísérletek során három különböző terhelési szintet teszteltem a ConfigMap paramétereinek módosításával (és utána `kubectl rollout restart`):

| Kísérlet | `REQUEST_INTERVAL` | `COMPUTE_DURATION` | `CONCURRENT_REQUESTS` | Megfigyelt hatás |
| :--- | :---: | :---: | :---: | :--- |
| **Low load** | `"15"` / `"8"` | `"1"` | `"1"` | Alacsony CPU-fogyasztás, a backend 2 replikán marad (illetve visszaskálázódik 2-re). |
| **Medium load** *(kezdeti)* | `"1"` | `"5"` | `"3"` | Folyamatos terhelés, növekvő CPU-fogyasztás a `python-backend` podokon. |
| **High load** | `"1"` | `"10"` | `"10"` | Magas CPU-fogyasztás (>200% a requesthez képest), a HPA felviszi a replikák számát 5-re. |

# 6. Resource management

A beállított resource-ok:

| Komponens               | CPU request | CPU limit | Memory request | Memory limit | QoS osztály |
| :---------------------- | :---------: | :-------: | :------------: | :----------: | :---------: |
| `python-backend`        |   `100m`    |  `500m`   |    `128Mi`     |   `256Mi`    | `Burstable` |
| `nginx-frontend`        |    `50m`    |  `250m`   |     `64Mi`     |   `128Mi`    | `Burstable` |
| `python-load-generator` |    `50m`    |  `200m`   |     `64Mi`     |   `128Mi`    | `Burstable` |

Terhelés közben a `kubectl top pods -n dggdb5` paranccsal néztem meg a podok erőforrás-kihasználtságát:

![screenshot](screenshots/Pasted%20image%2020261213231651.png)

## 6.1 Elméleti kérdések

1. **Mi a különbség a CPU request és CPU limit között?**
   A `request` a konténer (illetve a Pod ütemezésekor összeadva a Pod) számára garantált minimum erőforrás, ami alapján a Scheduler elhelyezi a Podot egy node-on.
   A `limit` a konténer által használható maximum felső korlát (`100m` = 0,1 vCPU mag).
2. **Mi történik, ha egy konténer túllépi a CPU limitjét?**
   Mivel a CPU „összenyomható” (*compressible*) erőforrás, a konténer nem áll le és nem indul újra, hanem a Linux kernel CFS ütemezője leszabályozza (*CPU throttling*), így a válaszidő lelassul.
3. **Mi történik, ha egy konténer túllépi a memória limitjét?**
   A memória már nem „összenyomható” erőforrás, így a kernel (*OOMKiller*) azonnal kilövi a folyamatot (`OOMKilled`), és a kubelet megpróbálja újraindítani a konténert.
4. **Melyik komponens fogyasztja a legtöbb CPU-t a High load kísérlet közben?**
   A `python-backend` Podok, mert azok végzik a számításigényes prímszám-keresést. A `python-load-generator` és az `nginx-frontend` csak könnyű hálózati I/O-t és HTTP várakozást végez.

## 6.2 HPA és CPU request összefüggése

- **Mi a kapcsolat a CPU request, a CPU kihasználtság és a HPA skálázás között?**
  A HPA a százalékos kihasználtságot a CPU requesthez viszonyítva számolja, nem a limithez: `kihasználtság = (aktuális_fogyasztás / CPU request)`. Nálunk `request = 100m` és a cél `50%`, így a küszöbérték `50m/pod`. Ha 2 pod átlagosan `150m`-t fogyaszt (`150%`), a HPA képlete szerint `ceil(2 × (150 / 50)) = 6`, amit a `maxReplicas: 5` korlát 5 podban maximalizál. CPU request nélkül a HPA nem tud százalékot számolni.

# 7. HPA

A resource-ok kezelését a backenden a HPA végzi, melynek a konfigurációs fájlja a `k8s/python-hpa.yaml` fájlban található:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: python-hpa
  namespace: dggdb5
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: python-backend
  minReplicas: 2
  maxReplicas: 5
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 50
```

A fontosabb sorok:
- `namespace`: A névtér, ahol érvényes lesz
- `scaleTargetRef`: kijelöli mire vonatkozzon a HPA (jelen esetben a `python-backend` Deploymenthez)
- `minReplicas`/`maxReplicas`: minimum és maximum replikaszám
- `resource`:
  - `name`: melyik erőforrásra vonatkozzon? (itt `cpu`)
  - `averageUtilization`: megmondja, mi a cél kihasználtság (jelenleg `50%`). Azaz ha 50%-nál több a CPU kihasználtság, skálázunk (horizontálisan, indít új podokat), ha hosszabb ideig kevesebb, kevesebb podot tart fenn.

## 7.2 Skálázás

### 7.2 A kísérlet: Minimum podok

Első lépésben megnéztem hány replikáról indulunk (1-1 frontend, terhelésgenerátor, 2 backend):

![screenshot](screenshots/Pasted%20image%2020261213232424.png)

Jelenleg alacsony terhelés van, a `configmap` fájl tartalma:

![screenshot](screenshots/Pasted%20image%2020261213233330.png)

### 7.2 B kísérlet: Felskálázás

A `load-generator-configmap.yaml` fájlban átírtam az értékeket, nagyobb terhelést szimulálva:

![screenshot](screenshots/Pasted%20image%2020261213233523.png)

Ezután a következő parancsokkal alkalmaztam a módosításokat:
```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n dggdb5
```
Eközben 2 terminálablakon figyeltem a CPU/memóriafogyasztást a `kubectl top pods` és `kubectl describe hpa python-hpa -n dggdb5` parancsokkal az egyikben, `kubectl get hpa -n dggdb5 -w` paranccsal a másikban:

**Az 1. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213234450.png)

**A 2. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213234422.png)

Az 1. terminálon látszanak az eventek, a terhelés, illetve hogy létrejöttek az új podok, a 2. terminálon pedig a HPA kimenete látható. Megfigyelhető, hogy 2 replikáról indultunk, majd 4-re, később a maximum 5-re skálázott, viszont tartós terhelés után sem skálázott 5 fölé, annak ellenére sem, hogy jóval meghaladja az 50%-os targetet.

### 7.2 C kísérlet: visszaskálázás

Ehhez a config fájlt átírtam alacsonyabb terhelés szimulálására:

![screenshot](screenshots/Pasted%20image%2020261213234900.png)

Majd ezt követően ismét megfigyeltem a két terminál kimenetét:

**Az 1. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213235547.png)

**A 2. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213235513.png)

Látható, hogy visszatértünk a kiinduló állapotba, csak 2 `python-backend` pod létezik. A logok alapján a visszafele skálázódás jóval több időt igényelt, mint a felfelé skálázódás.

# 8. Fault tolerance

A hibatűrés lényege, hogy amennyiben kiesik egy pod, azt automatikusan pótolja a kubernetes úgy, hogy a szolgáltatás lehetőleg ne szakadjon meg.

## 8.1 Python backend recovery

Ehhez szintén 2 terminált használtam. Az egyikben folyamatosan figyeltem a futó podokat a `kubectl get pods -n dggdb5 -w` paranccsal, a másikban pedig a `kubectl delete pod ... -n dggdb5` paranccsal töröltem az egyik `python-backend` podot, majd egyből utána `curl`-lel próbáltam elérni a szolgáltatást.

**Az 1. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261214001935.png)

**A 2. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261214001954.png)

Az 1. terminálon látható, hogy az `lql7s` végződésű podot töröltem, mely sikeresen végbe is ment, és a kiadott curl parancs is sikeresen végrehajtódott.
A 2. terminálon pedig látni lehet, hogy a kitörölt `lql7s` végű pod helyett egy új, `wxqls` végű `python-backend` nevű pod indult, már miközben az előző még `Terminating` fázisban volt.

## 8.2 Nginx pod törlése

Az Nginx pod törlését a pythonhoz hasonlóképpen tettem. Töröltem a podot, majd megfigyeltem a futó podokat és a frontend elérhetőségét.

![screenshot](screenshots/Pasted%20image%2020261214003325.png)

Itt látható, hogy a törölt Nginx pod helyére szintén egy újat hozott létre.

![screenshot](screenshots/Pasted%20image%2020261214003357.png)

Ezen a terminálon pedig látható, hogy az első curl parancsot még nem tudta teljesíteni, viszont a másodikat már igen, hiszen addigra létrejött az új pod.

## 8.3 Elméleti kérdések (A feladat 7. fejezetéből)

- **Mi a szerepe a Deployment-nek, a ReplicaSet-nek és a Service-nek?**
  - **Deployment:** deklaratív módon leírja a kívánt állapotot (image, env, replikaszám) és vezérli a frissítéseket.
  - **ReplicaSet:** a Deployment által létrehozott vezérlő, amely folyamatosan figyeli és biztosítja, hogy mindig pontosan a kívánt számú egészséges Pod fusson.
  - **Service:** állandó, egyetlen IP-címet és belső DNS nevet biztosít, elosztja a forgalmat az élő Podok között.

- **Miért nem teszi tönkre véglegesen az alkalmazást egy Pod törlése?**
  Mert a Podot a ReplicaSet felügyeli: amint a Pod megszűnik, a tényleges állapot (1 Pod) eltér a kívánt állapottól (2 Pod), ezért a kubernetes azonnal létrehoz egy új csere-Podot, a Service pedig automatikusan kiveszi a törölt podot az endpointokból és felveszi az újat.

- **Mi történik a HPA replikaszámmal, ha törlünk egy Python Podot?**
  A ReplicaSet azonnal pótolja a törölt Podot a HPA által előírt kívánt replikaszámra. Ha nagy terhelés közben töröljük, átmenetileg a többi Podra nagyobb CPU terhelés juthat, ami miatt feljebb skálázhat a HPA.

# 9. Helm

A helm setupolásához először le kellett állítani a sima `.yaml` fájlokkal létrehozott erőforrásokat.

```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ kubectl delete -f k8s/
configmap "load-generator-config" deleted
deployment.apps "python-load-generator" deleted
configmap "nginx-config" deleted
deployment.apps "nginx-frontend" deleted
service "nginx-frontend" deleted
deployment.apps "python-backend" deleted
horizontalpodautoscaler.autoscaling "python-hpa" deleted
service "python-backend" deleted
kube@jump:~/work/dggdb5/ajanlottjegy-hw$
```

A helm konfig fájlok tartalma:
Megjegyzés: mivel a helm csak kisbetűs neveket engedett, illetve a mappa neve meg kell hogy egyezzen a chart nevével, ezért a mappa neve `dggdb5hw` lett.

`Chart.yaml`:
```yaml
apiVersion: v2
name: dggdb5hw
description: nginx+python kontener cloud hw
type: application
version: 1.0.0
appVersion: "2.0"
```

`values.yaml`:

```yaml
python:
  image:
    repository: bbdenes/python-homework
    tag: "2.0"
    pullPolicy: IfNotPresent
  replicas: 2
  version: "2.0"
  service:
    type: ClusterIP
    port: 8080
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "500m"
      memory: "256Mi"

hpa:
  minReplicas: 2
  maxReplicas: 5
  targetCPUUtilizationPercentage: 50

nginx:
  image:
    repository: nginx
    tag: "1.27-alpine"
    pullPolicy: IfNotPresent
  replicas: 1
  service:
    type: NodePort
    port: 80
    nodePort: 32676
  resources:
    requests:
      cpu: "50m"
      memory: "64Mi"
    limits:
      cpu: "250m"
      memory: "128Mi"
  htmlTitle: "Kubernetes Two-Tier Web Application (Helm)"

loadGenerator:
  replicas: 1
  resources:
    requests:
      cpu: "50m"
      memory: "64Mi"
    limits:
      cpu: "200m"
      memory: "128Mi"
  config:
    requestInterval: 1
    computeDuration: 5
    concurrentRequests: 3
```

`config` fájlok: lényegében azonos az eddigi `.yaml` fájlokéval a `k8s` mappából, kivéve a kért módosítások, amiket a `values.yaml` fájlból kell átvenni.

A könnyebb futtathatóság érdekében készítettem egy `deploy.sh` fájlt a gyökérben, melynek a tartalma a következő:

```sh
#!/usr/bin/env bash
set -euo pipefail

RELEASE_NAME="dggdb5hw"
NAMESPACE="dggdb5"
CHART_PATH="./helm/dggdb5hw"

if ! command -v helm >/dev/null 2>&1; then
  echo "HIBA"
  exit 1
fi

echo "Deployment indítása: Release: $RELEASE_NAME, Namespace: $NAMESPACE"
helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
  --namespace "$NAMESPACE" \
  --create-namespace

echo ""
echo "Helm release állapota"
helm status "$RELEASE_NAME" -n "$NAMESPACE"

echo ""
echo "Kubernetes állapota"
kubectl get all,hpa -n "$NAMESPACE"
```

Itt megnézzük van-e helm a gépen, amennyiben nincs, hibát dobunk, majd lefuttatjuk a helm deploy parancsot és kiírjuk az aktuális állapotot.

## Helm validáció

### A-C demó
A chart validációja, a kubernetes resource-ok renderelése és az installáció is működik:

![screenshot](screenshots/Pasted%20image%2020261214213531.png)

### C demó - deployment

![screenshot](screenshots/Pasted%20image%2020261214213716.png)

### D demó - A release vizsgálata

![screenshot](screenshots/Pasted%20image%2020261214214326.png)

### E demó - Konfiguráció változtatás

A `values.yaml` fájlban megváltoztattam az nginx frontend html címsorát:

![screenshot](screenshots/Pasted%20image%2020261214214829.png)

Ezt követően újra deploy, majd curl:
```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ ./deploy.sh
Deployment indítása: Release: dggdb5hw, Namespace: dggdb5
Release "dggdb5hw" has been upgraded. Happy Helming!
.
.
.
 TARGETS         MINPODS   MAXPODS   REPLICAS   AGE
horizontalpodautoscaler.autoscaling/python-hpa   Deployment/python-backend   cpu: 225%/50%   2         5         5          12m
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ curl -i node-3:32676 | grep h1
  % Total    % Received % Xferd  Average Speed   Time    Time     Time  Current
                                 Dload  Upload   Total   Spent    Left  Speed
100  1127  100  1127    0     0   269k      0 --:--:-- --:--:-- --:--:--  366k
  <h1>Kubernetes From Helm 2.0</h1>
```

### F demó - uninstall
Az uninstallhoz a következő parancsot futtattam:
```bash
helm uninstall dggdb5hw -n dggdb5
kubectl get all,hpa -n dggdb5
```

Mely a következő kimenetet adta:

![screenshot](screenshots/Pasted%20image%2020261214215727.png)

### 9.f kérdés: Mi törlődik helm uninstall során, és mi történik a névtérrel?

A `helm uninstall` törli a chart által létrehozott összes Kubernetes erőforrást. Maga a `dggdb5` namespace azonban megmarad, mivel azt nem a chart sablonjai hozták létre, hanem a Helm `--create-namespace` opciója. Így a `./deploy.sh` újrafuttatásával az alkalmazás gond nélkül újratelepíthető a megmaradt `dggdb5` névtérbe.

# 10. Test results

## 1. Access the frontend

![screenshot](screenshots/Pasted%20image%2020261213222147.png)

Egy `curl` paranccsal le lehet kérdezni a frontend állapotát, de egy ssh tunnel segítségével a saját laptopomon, grafikus böngészőben is elérhető:

![screenshot](screenshots/Pasted%20image%2020261213222203.png)

## 2. Call `/api/message`

![screenshot](screenshots/Pasted%20image%2020261213222559.png)

A `curl` parancs hatására visszakaptuk üzenetben, amit a python backendben beprogramoztam, hogy küldjön üzenetként. Ez fog majd változni a „frissítéskor”.

## 3. Call `/api/info` repeatedly
Ehhez egy bash `for` ciklust használtam (`for i in {1..10}; do curl 10.254.2.114:32676/api/info; echo ""; done`).
Mint látható, jelenleg 2 pod fut (2 fajta hostname-et ad vissza a kérés), és köztük osztja meg a terhelést a service:

![screenshot](screenshots/Pasted%20image%2020261213223806.png)

## 4. Call `/api/compute`
A kiadott parancs: `curl 10.254.2.114:32676/api/compute?seconds=3`

![screenshot](screenshots/Pasted%20image%2020261213224029.png)

## 5. Inspect backend replicas
A backend replikákat a `kubectl get po -n dggdb5` paranccsal kérdeztem le, míg a HPA-ról a `kubectl get hpa -n dggdb5` paranccsal szereztem információkat:

![screenshot](screenshots/Pasted%20image%2020261213224429.png)

A képernyőképen látszik, hogy jelenleg 3 backend példány fut, illetve az is, hogy minimum 2, maximum 5 replikát engedélyez a HPA.

## 6. Inspect resource consumption
A rendelkezésre álló erőforrásokat a `kubectl top pods -n dggdb5` paranccsal kérdeztem le, itt láthatók a podok CPU és memória kihasználtsága:

![screenshot](screenshots/Pasted%20image%2020261213225002.png)

## 7. Increase load-generator workload
(a teljes leírás a 7. fejezet Kísérletében található)

A `load-generator-configmap.yaml` fájlban átírtam az értékeket, nagyobb terhelést szimulálva:

![screenshot](screenshots/Pasted%20image%2020261213233523.png)

Ezután a következő parancsokkal alkalmaztam a módosításokat:
```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n dggdb5
```

## 8. Observe HPA
(a teljes leírás a 7. fejezet Kísérletében található)

2 terminálablakon figyeltem a CPU/memóriafogyasztást a `kubectl top pods` és `kubectl describe hpa python-hpa -n dggdb5` parancsokkal az egyikben, `kubectl get hpa -n dggdb5 -w` paranccsal a másikban:

**Az 1. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213234450.png)

**A 2. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261213234422.png)

Az 1. terminálon látszanak az eventek, a terhelés, illetve hogy létrejöttek az új podok, a 2. terminálon pedig a HPA kimenete látható. Megfigyelhető, hogy 2 replikáról indultunk, majd 4-re, később a maximum 5-re skálázott, viszont tartós terhelés után sem skálázott 5 fölé, annak ellenére sem, hogy jóval meghaladja az 50%-os targetet.

## 9. Reduce generated load

Ehhez a config fájlt átírtam alacsonyabb terhelés szimulálására:

![screenshot](screenshots/Pasted%20image%2020261213234900.png)

A terminál kimenetén a következő lehet megfigyelni:

![screenshot](screenshots/Pasted%20image%2020261213235513.png)

Látható, hogy visszatértünk a kiinduló állapotba, csak 2 `python-backend` pod létezik. A logok alapján a visszafele skálázódás jóval több időt igényelt, mint a felfelé skálázódás.

## 10. Delete a Python pod

Ehhez 2 terminált használtam. Az egyikben folyamatosan figyeltem a futó podokat a `kubectl get pods -n dggdb5 -w` paranccsal, a másikban pedig a `kubectl delete pod ... -n dggdb5` paranccsal töröltem az egyik `python-backend` podot, majd egyből utána `curl`-lel próbáltam elérni a szolgáltatást.

**Az 1. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261214001935.png)

**A 2. terminál kimenete:**

![screenshot](screenshots/Pasted%20image%2020261214001954.png)

Az 1. terminálon látható, hogy az `lql7s` végződésű podot töröltem, mely sikeresen végbe is ment, és a kiadott curl parancs is sikeresen végrehajtódott.

## 11. Delete the Nginx pod
Az Nginx pod törlését a pythonhoz hasonlóképpen tettem. Töröltem a podot, majd megfigyeltem a futó podokat és a frontend elérhetőségét.

![screenshot](screenshots/Pasted%20image%2020261214003325.png)

Itt látható, hogy a törölt Nginx pod helyére szintén egy újat hozott létre.

![screenshot](screenshots/Pasted%20image%2020261214003357.png)

Ezen a terminálon pedig látható, hogy az első curl parancsot még nem tudta teljesíteni, viszont a másodikat már igen, hiszen addigra létrejött az új pod.

## 12. Change a configMap

Mivel a python configmapját már változtattam, most az Nginx configmapját fogom:

![screenshot](screenshots/Pasted%20image%2020261214173710.png)

A `title` és `h1` elemek szövegét módosítottam. Egy `kubectl apply` és egy `kubectl rollout restart` után látható is az új weblap:

![screenshot](screenshots/Pasted%20image%2020261214175953.png)

## 13. Upgrade a Python image

A python image frissítését szintén saját környezetben végeztem (majd átmásoltam az új `app.py` fájlt). Az `app.py` fájlban átírtam a `/api/message` visszatérési üzenetét, illetve **az `APP_VERSION` számát**:

![screenshot](screenshots/Pasted%20image%2020261214180757.png)

A következő parancsokkal pedig ismét lebuildeltem és pusholtam az image-t Docker Hubra:

```bash
root@Container-playground:~# docker build -t bbdenes/python-homework:2.0 ajanlottjegy/
[+] Building 7.2s (11/11) FINISHED                                                                                                           docker:default
 => [internal] load build definition from Dockerfile                               
.
.
.
 => => unpacking to docker.io/bbdenes/python-homework:2.0                                                                                              0.2s
root@Container-playground:~# docker push bbdenes/python-homework:2.0
The push refers to repository [docker.io/bbdenes/python-homework]
ac4f3e55c849: Layer already exists
44136fa355b3: Already exists
27f0350322e8: Pushed
40748add9f4f: Layer already exists
03bf319e97a9: Layer already exists
92af0f9faca5: Layer already exists
7cb68d39cd28: Layer already exists
4fb3859098e1: Layer already exists
24ef24366fc1: Layer already exists
cfb19622beb4: Pushed
2.0: digest: sha256:d5c2dede27db6573fa496b988a0e5eb38936105a6d9f80115ee9e7e182e11673 size: 856
root@Container-playground:~#
```

Ezt követően a klaszteren módosítottam a `python-deployment.yaml` fájlt és újra apply-oltam:

![screenshot](screenshots/Pasted%20image%2020261214181754.png)

![screenshot](screenshots/Pasted%20image%2020261214182234.png)

Az új üzenet (a kódoláson kívül) sikeresen megjelent a backenden.

## 14. Deploy using Helm

A helm-mel való deployhoz a következő parancsot adtam ki:
```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ helm upgrade --install dggdb5hw ./helm/dggdb5hw --namespace dggdb5 --create-namespace
Release "dggdb5hw" does not exist. Installing it now.
NAME: dggdb5hw
LAST DEPLOYED: Mon Dec 14 19:07:38 2026
NAMESPACE: dggdb5
STATUS: deployed
REVISION: 1
TEST SUITE: None
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ kubectl get po -n dggdb5
NAME                                     READY   STATUS    RESTARTS   AGE
nginx-frontend-5d8d8bd997-q44qx          1/1     Running   0          12s
python-backend-69c967ccf7-dd5b2          1/1     Running   0          12s
python-backend-69c967ccf7-kmdm9          0/1     Running   0          12s
python-load-generator-6c47d46647-sl6tc   1/1     Running   0          12s
```

## 15. Upgrade using Helm

A `values.yaml` fájlban megváltoztattam az nginx frontend html címsorát:

![screenshot](screenshots/Pasted%20image%2020261214214829.png)

Ezt követően újra deploy, majd curl:
```bash
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ ./deploy.sh
Deployment indítása: Release: dggdb5hw, Namespace: dggdb5
Release "dggdb5hw" has been upgraded. Happy Helming!
.
.
.
 TARGETS         MINPODS   MAXPODS   REPLICAS   AGE
horizontalpodautoscaler.autoscaling/python-hpa   Deployment/python-backend   cpu: 225%/50%   2         5         5          12m
kube@jump:~/work/dggdb5/ajanlottjegy-hw$ curl -i node-3:32676 | grep h1
  % Total    % Received % Xferd  Average Speed   Time    Time     Time  Current
                                 Dload  Upload   Total   Spent    Left  Speed
100  1127  100  1127    0     0   269k      0 --:--:-- --:--:-- --:--:--  366k
  <h1>Kubernetes From Helm 2.0</h1>
```

## 16. Uninstall using Helm
Az uninstallhoz a következő parancsot futtattam:
```bash
helm uninstall dggdb5hw -n dggdb5
kubectl get all,hpa -n dggdb5
```

Mely a következő kimenetet adta:

![screenshot](screenshots/Pasted%20image%2020261214215727.png)
