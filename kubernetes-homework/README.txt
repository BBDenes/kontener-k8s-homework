7.Fejezet (A fő README.md-ben 8.) elméleti kérdései:

Mi a szerepe a Deployment-nek, a ReplicaSet-nek és a Service-nek?

Deployment: deklaratív módon leírja a kívánt állapotot (image, env, replikaszám) és vezérli a frissítéseket.
ReplicaSet: a Deployment által létrehozott vezérlő, amely folyamatosan figyeli és biztosítja,
hogy mindig pontosan a kívánt számú egészséges Pod fusson. 
Service: állandó, egyetlen IP-címet és belső DNS nevet biztosít,elosztja a forgalmat az élő Podok között.

Miért nem teszi tönkre véglegesen az alkalmazást egy Pod törlése?

Mert a Podot a ReplicaSet felügyeli: amint a Pod megszűnik, a tényleges állapot (1 Pod) eltér a kívánt állapottól (2 Pod), ezért a kubernetes azonnal létrehoz egy új csere-Podot, a Service pedig automatikusan kiveszi a törölt podot az endpointokból és felveszi az újat.


Mi történik a HPA replikaszámmal, ha törlünk egy Python Podot?

A ReplicaSet azonnal pótolja a törölt Podot a HPA által előírt kívánt replikaszámra. Ha nagy terhelés közben töröljük, átmenetileg a többi Podra nagyobb CPU terhelés juthat, ami miatt feljebb skálázhat a HPA.
