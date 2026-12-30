# Bastion PAM : encadrer les accès privilégiés

*🇬🇧 [English version below](#bastion-pam-managing-privileged-access).*

`Python` `FastAPI` `SQLite` `Paramiko` `Active Directory` `nginx`

Projet personnel, décembre 2025 à mai 2026.

## En bref

Un **bastion PAM** (*Privileged Access Management*) est un point de passage obligatoire entre les administrateurs et les serveurs sensibles. Au lieu de se connecter en direct, l'administrateur passe par le bastion, qui :

1. **vérifie son identité** sur l'annuaire de l'entreprise (Active Directory) ;
2. lui **ouvre un accès pour une durée limitée**, seulement après l'approbation d'une autre personne ;
3. **enregistre toute la session**, pour qu'on puisse la revoir plus tard.

L'image à retenir : c'est le comptoir d'accueil surveillé d'un bâtiment sécurisé. Personne n'entre sans montrer son badge, sans qu'on note qui il va voir et pour combien de temps, et sans caméra dans le couloir.

## Contexte

Les comptes d'administrateur ouvrent toutes les portes : un seul mot de passe qui fuite, et c'est tout le parc qui tombe. Dans beaucoup d'organisations, ces comptes sont partagés entre plusieurs personnes, restent actifs en permanence, et personne ne sait vraiment qui a fait quoi, ni quand. C'est exactement le genre de zone d'ombre qu'un attaquant cherche.

Un bastion PAM répond à ce problème en imposant ce point de passage unique. Il vérifie qui demande l'accès, l'accorde pour une durée limitée après approbation, et enregistre tout ce qui est fait pendant la session.

![Le problème des accès privilégiés : sans bastion contre avec bastion](images/le-probleme.png)
*Le constat de départ : sans bastion, des connexions directes, des comptes partagés et permanents, aucune preuve. Avec bastion, un passage unique, authentifié, accordé à la demande et tracé.*

Mon objectif : concevoir et construire ce point de passage de bout en bout, d'un portail web jusqu'au rejeu d'une session, de sorte que la traçabilité ne dépende d'aucune bonne volonté de l'utilisateur.

![Objectifs et périmètre du projet](images/objectifs.png)
*Le périmètre visé : contrôle d'identité centralisé, gestion des accès Just-In-Time avec validation, et traçabilité totale des sessions SSH et RDP.*

## Architecture

Le bastion sépare le réseau en trois zones, derrière deux pare-feux : aucun flux direct n'existe entre le poste de l'administrateur et les serveurs cibles. Tout passe par la zone centrale, isolée et surveillée.

```mermaid
flowchart LR
    A[Poste admin] -->|Pare-feu 1| D
    subgraph D[DMZ : cœur du bastion]
        P[Portail web<br/>demandes et approbations] --> SM[Session Manager<br/>proxy SSH / RDP]
        V[(Coffre chiffré<br/>des secrets)] --> SM
        AD[(Active Directory)] --> P
    end
    SM -->|Pare-feu 2| T[Serveurs cibles<br/>Linux SSH et Windows RDP]
```

![Architecture réseau en trois zones, imposée par deux pare-feux](images/architecture-3-zones.png)
*Même si le poste admin est compromis, il n'existe aucun accès direct vers les serveurs cibles : tout le trafic traverse la DMZ.*

Pourquoi trois zones et deux pare-feux ? Pour qu'un attaquant qui prend le contrôle d'un poste d'administration ne gagne rien : il se heurte toujours au bastion, qui ne laisse passer qu'un accès autorisé, limité dans le temps et enregistré. On parle de *défense en profondeur* : plusieurs barrières indépendantes plutôt qu'un seul mur.

## Démarche

J'ai bâti le bastion autour de quelques principes de sécurité. Pour chacun, voici **le risque qu'il élimine** et **la fonction concrète** qui le met en œuvre :

- **Authentification sur l'annuaire (Active Directory).** Risque évité : des comptes locaux en double, difficiles à révoquer quand quelqu'un part. Le bastion ne gère aucun mot de passe en propre, il s'appuie sur l'annuaire de l'entreprise, seule source de vérité pour les identités.
- **Contrôle des rôles (RBAC), quatre rôles distincts** : *demandeur*, *approbateur*, *auditeur*, *administrateur*. Risque évité : qu'une même personne demande un accès et se l'accorde à elle-même. La séparation entre celui qui demande et celui qui approuve est au cœur du modèle (principe de séparation des pouvoirs).
- **Accès Just-In-Time.** Risque évité : les accès permanents qu'on oublie de fermer. Un accès se demande avec une justification et une durée, s'approuve, puis **expire tout seul**. Aucune porte ne reste ouverte par oubli.
- **Coffre-fort chiffré (Fernet).** Risque évité : que l'administrateur voie, copie ou réutilise le mot de passe du serveur. Les secrets sont injectés par le proxy à la place de l'utilisateur ; le secret stocké et le secret utilisé restent séparés.
- **Proxy de session (Paramiko, relais WebSocket vers SSH).** Risque évité : une action faite « dans le dos » du système, sans trace. Chaque session est enregistrée en continu, au format asciinema, et rejouable frappe par frappe.
- **Accès de secours (*break-glass*).** Risque évité : rester bloqué dehors le jour où l'annuaire tombe. Une procédure exceptionnelle, elle-même tracée et génératrice d'alerte, permet d'entrer en urgence sans affaiblir le reste.

![Les fonctionnalités livrées du bastion](images/fonctionnalites.png)
*Le périmètre livré : authentification AD, accès Just-In-Time, proxy SSH/RDP, coffre chiffré, audit et rejeu, notifications, historique complet.*

Côté technique, le bastion est une application Python/FastAPI avec des gabarits Jinja2, derrière un reverse proxy nginx. Le moteur de sessions relaie le WebSocket du navigateur vers SSH grâce à Paramiko, et enregistre tout au format asciinema v2.

![Les technologies derrière chaque étape de la démonstration](images/technologies.png)
*La pile technique : application web FastAPI, moteur de sessions Paramiko, coffre Fernet, authentification Active Directory, et une infrastructure en trois zones.*

Le parcours complet d'un accès privilégié, du login à l'audit :

```mermaid
sequenceDiagram
    participant U as Demandeur
    participant B as Bastion
    participant R as Approbateur
    participant S as Serveur cible
    U->>B: Login (Active Directory)
    U->>B: Demande d'accès (serveur, durée, motif)
    R->>B: Approbation
    U->>S: Session SSH / RDP via le proxy
    B->>B: Enregistrement continu de la session
    Note over B: L'accès expire automatiquement
```

![Les couches de sécurité du bastion : réseau, identité, secrets, audit](images/securite-en-profondeur.png)
*La défense en profondeur : aucune couche seule ne protège tout, mais leur combinaison fait qu'aucun point unique de défaillance ne compromet l'ensemble.*

## L'application en fonctionnement

Au-delà des schémas, voici le bastion réellement en service. Chaque rôle n'ouvre que ce que son profil autorise, et une session s'ouvre directement dans le navigateur, sans client SSH installé sur le poste.

![Portail connecté en tant qu'auditeur](images/portail-auditeur.png)
*Le portail en tant qu'**auditeur** : il ne peut que consulter et rejouer les sessions enregistrées, sans jamais ouvrir d'accès lui-même.*

![Portail connecté en tant qu'approbateur](images/portail-approbateur.png)
*Le portail en tant qu'**approbateur** : il valide les demandes d'accès aux serveurs sensibles, un rôle séparé de celui qui les demande.*

![Session SSH ouverte dans le navigateur, relayée par le proxy](images/session-ssh.png)
*Une **session SSH** ouverte entièrement dans le navigateur : le proxy relaie le WebSocket vers le serveur cible et enregistre tout en continu. Noms de comptes, adresses IP et horodatages sont masqués.*

## Comment est organisé ce dépôt

Pour s'y retrouver rapidement :

```
code/
  portail/        Le cœur publié : le portail web (authentification + contrôle d'accès)
    main.py          Login, provisioning Just-In-Time, tableau de bord par rôle
    ldap_auth.py     Authentification Active Directory, correspondance groupe vers rôle
    database.py      Modèle SQLite : utilisateurs, cibles, règles d'accès
    seed.py          Crée la base et l'inventaire des cibles
    test_ldap.py     Vérifie la connexion à l'annuaire
    templates/       Pages login et tableau de bord (Jinja2)
  session/        La brique de connexion SSH (base du proxy de session)
    test_ssh.py      Connexion SSH via Paramiko
config/           Reverse proxy nginx, service systemd, réseau des VM
images/           Captures du projet
```

Si vous découvrez le projet, commencez par [`code/portail/main.py`](code/portail/main.py) (le parcours d'un accès) puis [`ldap_auth.py`](code/portail/ldap_auth.py) (comment un compte de l'annuaire devient un rôle dans le bastion).

## Ce que ce dépôt contient, et ce qu'il ne contient pas

Ce dépôt contient **une partie du code réel du projet**, nettoyée des données sensibles : le **portail d'authentification et de contrôle d'accès**, qui est la brique centrale du bastion.

Le bastion complet, tel que décrit plus haut et montré sur les captures, a été réalisé sur des VM. Le code publié ici en est le **socle** : l'authentification Active Directory, le provisioning Just-In-Time par rôle, et l'inventaire des cibles.

**Ne sont pas inclus dans ce dépôt** (ils existaient dans le projet sur VM, mais ne font pas partie des fichiers publiés ici) : le **relais WebSocket vers SSH** complet, l'**enregistrement asciinema** et le rejeu des sessions, le **coffre de secrets Fernet**, et le **workflow de demande et d'approbation** d'accès. Les captures de la section précédente montrent ces fonctions en service ; le code correspondant n'est pas redistribué ici.

> **Nettoyage.** Les adresses IP ont été remplacées par des plages d'exemple (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, RFC 5737), les noms de comptes par des exemples génériques, et les mots de passe et clés par des valeurs factices (`MotDePasse_Exemple`, `change-me-en-prod`). La configuration nginx d'origine n'étant pas dans l'export, `nginx-pam-portal.conf` est un **exemple reconstitué**. À adapter avant tout usage.

## Reproduire ce lab

**Prérequis** : trois VM Debian 12 (portail d'accès, moteur de sessions, serveur cible Linux) et un contrôleur de domaine Active Directory, répartis sur les trois zones derrière les deux pare-feux.

**1. Active Directory.** Créez l'OU `PAM` et les groupes `Admins-PAM`, `Auditeurs-PAM`, `Approbateurs-PAM`, puis des comptes de test dans ces groupes. Adaptez `AD_HOST`, `AD_DOMAIN` et `AD_BASE_DN` dans [`ldap_auth.py`](code/portail/ldap_auth.py).

**2. Portail d'accès** (VM access) :

```bash
cd code/portail
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python seed.py          # crée la base SQLite et l'inventaire des cibles
uvicorn main:app --host 127.0.0.1 --port 8000
```

Le portail démarre alors sur `http://127.0.0.1:8000` et sert la page de connexion. Mettez-le derrière nginx ([`config/nginx-pam-portal.conf`](config/nginx-pam-portal.conf)) et faites-en un service avec [`config/pam-portal.service`](config/pam-portal.service) (`/opt/pam-portal`). Vérifiez l'authentification AD avec `python test_ldap.py` (nécessite un véritable Active Directory joignable).

> **Testé jusqu'où ?** Le portail a été lancé avec ces fichiers : `seed.py` crée bien la base, et la **page de connexion répond** (`GET /` donne 200, `/dashboard` redirige vers le login sans session). L'**authentification elle-même n'est pas testable sans un Active Directory** réel. Les versions épinglées de `requirements.txt` peuvent nécessiter un léger ajustement selon votre Python.

**3. Moteur de sessions** (VM session) : installez les dépendances de [`code/session/`](code/session/) et validez l'accès SSH à la cible avec `test_ssh.py` (renseignez l'hôte et le compte cibles). C'est la brique qui, dans le projet complet, relaie le WebSocket du navigateur vers SSH et enregistre la session.

**4. Réseau** : appliquez `interfaces-access-01` et `interfaces-session-01` (avec vos vraies adresses) pour l'isolement en trois zones, et vérifiez qu'aucun flux direct ne contourne le moteur de sessions.

## Résultat

Le bastion couvre le cycle de vie complet d'un accès privilégié : demande, approbation, session encadrée, expiration, puis audit. Un auditeur retrouve une session et la rejoue entièrement, frappe par frappe, à froid. Les secrets restent dans le coffre, jamais exposés à l'administrateur. L'isolement réseau fait qu'une compromission du poste admin ne donne aucun accès direct aux cibles.

![Bilan et perspectives du projet](images/bilan.png)
*Un socle fonctionnel et démontré, avec des axes clairs de montée en maturité : durcissement de l'infrastructure, gestion plus fine des droits, confort du portail, et tableaux de bord d'audit.*

## Limites connues

- Base de données **SQLite** : elle convient à la maquette et à un volume modéré de sessions, mais une mise en production viserait un moteur client-serveur (PostgreSQL) pour la concurrence et la sauvegarde.
- Maquette montée sous VMware : un seul exemplaire de chaque composant, pas de haute disponibilité.
- Le périmètre couvre SSH et RDP ; d'autres protocoles d'administration resteraient à ajouter.

## Ce que ce lab permet d'apprendre

Un accès privilégié ne se sécurise pas avec un seul verrou mais avec une chaîne : identité, autorisation limitée dans le temps, secret jamais révélé, et trace que l'utilisateur ne peut pas contourner. Le proxy de session en est la partie la plus instructive : enregistrer ce qui se passe *à l'intérieur* d'un tunnel SSH suppose de comprendre finement le protocole, et c'est ce qui transforme un simple pare-feu en véritable bastion.

---

# Bastion PAM: managing privileged access

*🇫🇷 [Version française plus haut](#bastion-pam--encadrer-les-accès-privilégiés).*

`Python` `FastAPI` `SQLite` `Paramiko` `Active Directory` `nginx`

Personal project, December 2025 to May 2026.

## In short

A **PAM bastion** (*Privileged Access Management*) is a mandatory gateway between administrators and sensitive servers. Instead of connecting directly, the administrator goes through the bastion, which:

1. **checks their identity** against the company directory (Active Directory);
2. **opens access for a limited time**, only after someone else approves it;
3. **records the whole session**, so it can be reviewed later.

The image to keep in mind: it is the supervised reception desk of a secure building. Nobody enters without showing their badge, without a note of who they are visiting and for how long, and without a camera in the corridor.

## Background

Administrator accounts open every door: a single leaked password, and the whole estate falls. In many organizations these accounts are shared among several people, stay active permanently, and nobody really knows who did what, or when. That is exactly the kind of blind spot an attacker looks for.

A PAM bastion answers this by enforcing that single gateway. It checks who requests access, grants it for a limited time after approval, and records everything done during the session.

![The privileged access problem: without a bastion versus with a bastion](images/le-probleme.png)
*The starting point: without a bastion, direct connections, shared and permanent accounts, no evidence. With a bastion, a single gateway, authenticated, granted on demand and traced.*

My goal: to design and build this gateway end to end, from a web portal all the way to replaying a session, so that traceability does not depend on any user's goodwill.

![Project goals and scope](images/objectifs.png)
*The intended scope: centralized identity control, Just-In-Time access management with approval, and full traceability of SSH and RDP sessions.*

## Architecture

The bastion splits the network into three zones, behind two firewalls: no direct flow exists between the administrator's workstation and the target servers. Everything goes through the central, isolated and monitored zone.

```mermaid
flowchart LR
    A[Admin workstation] -->|Firewall 1| D
    subgraph D[DMZ: core of the bastion]
        P[Web portal<br/>requests and approvals] --> SM[Session Manager<br/>SSH / RDP proxy]
        V[(Encrypted secrets<br/>vault)] --> SM
        AD[(Active Directory)] --> P
    end
    SM -->|Firewall 2| T[Target servers<br/>Linux SSH and Windows RDP]
```

![Three-zone network architecture, enforced by two firewalls](images/architecture-3-zones.png)
*Even if the admin workstation is compromised, there is no direct access to the target servers: all traffic crosses the DMZ.*

Why three zones and two firewalls? So that an attacker who takes over an administration workstation gains nothing: they always hit the bastion, which only lets through an access that is authorized, time-limited and recorded. This is *defence in depth*: several independent barriers rather than a single wall.

## Approach

I built the bastion around a few security principles. For each one, here is **the risk it removes** and **the concrete function** that implements it:

- **Directory authentication (Active Directory).** Risk removed: duplicate local accounts, hard to revoke when someone leaves. The bastion manages no password of its own, it relies on the company directory, the single source of truth for identities.
- **Role-based access control (RBAC), four distinct roles**: *requester*, *approver*, *auditor*, *administrator*. Risk removed: that one person both requests an access and grants it to themselves. The separation between who requests and who approves is at the heart of the model (separation of duties).
- **Just-In-Time access.** Risk removed: permanent accesses that nobody remembers to close. An access is requested with a justification and a duration, approved, then **expires on its own**. No door is left open by oversight.
- **Encrypted vault (Fernet).** Risk removed: that the administrator sees, copies or reuses the server's password. Secrets are injected by the proxy on the user's behalf; the stored secret and the used secret stay separate.
- **Session proxy (Paramiko, WebSocket to SSH relay).** Risk removed: an action done behind the system's back, with no trace. Each session is recorded continuously, in asciinema format, and replayable keystroke by keystroke.
- **Break-glass access.** Risk removed: being locked out the day the directory goes down. An exceptional procedure, itself traced and alert-generating, allows emergency entry without weakening the rest.

![The delivered features of the bastion](images/fonctionnalites.png)
*The delivered scope: AD authentication, Just-In-Time access, SSH/RDP proxy, encrypted vault, audit and replay, notifications, full history.*

On the technical side, the bastion is a Python/FastAPI application with Jinja2 templates, behind an nginx reverse proxy. The session engine relays the browser's WebSocket to SSH using Paramiko, and records everything in asciinema v2 format.

![The technologies behind each step of the demo](images/technologies.png)
*The technical stack: FastAPI web application, Paramiko session engine, Fernet vault, Active Directory authentication, and a three-zone infrastructure.*

The full journey of a privileged access, from login to audit:

```mermaid
sequenceDiagram
    participant U as Requester
    participant B as Bastion
    participant R as Approver
    participant S as Target server
    U->>B: Login (Active Directory)
    U->>B: Access request (server, duration, reason)
    R->>B: Approval
    U->>S: SSH / RDP session through the proxy
    B->>B: Continuous session recording
    Note over B: Access expires automatically
```

![The bastion's security layers: network, identity, secrets, audit](images/securite-en-profondeur.png)
*Defence in depth: no single layer protects everything, but their combination means no single point of failure compromises the whole.*

## The application in action

Beyond the diagrams, here is the bastion actually in service. Each role only opens what its profile allows, and a session opens directly in the browser, without any SSH client installed on the workstation.

![Portal signed in as an auditor](images/portail-auditeur.png)
*The portal as an **auditor**: it can only view and replay recorded sessions, never open an access itself.*

![Portal signed in as an approver](images/portail-approbateur.png)
*The portal as an **approver**: it validates access requests to sensitive servers, a role separate from the one that requests them.*

![SSH session opened in the browser, relayed by the proxy](images/session-ssh.png)
*An **SSH session** opened entirely in the browser: the proxy relays the WebSocket to the target server and records everything continuously. Account names, IP addresses and timestamps are masked.*

## How this repository is organized

To find your way quickly:

```
code/
  portail/        The published core: the web portal (authentication + access control)
    main.py          Login, Just-In-Time provisioning, per-role dashboard
    ldap_auth.py     Active Directory authentication, group to role mapping
    database.py      SQLite model: users, targets, access rules
    seed.py          Creates the database and the target inventory
    test_ldap.py     Checks the directory connection
    templates/       Login and dashboard pages (Jinja2)
  session/        The SSH connection building block (base of the session proxy)
    test_ssh.py      SSH connection via Paramiko
config/           nginx reverse proxy, systemd service, VM networking
images/           Project screenshots
```

If you are new to the project, start with [`code/portail/main.py`](code/portail/main.py) (the journey of an access) then [`ldap_auth.py`](code/portail/ldap_auth.py) (how a directory account becomes a role in the bastion).

## What this repository contains, and what it does not

This repository contains **part of the project's real code**, cleaned of sensitive data: the **authentication and access-control portal**, which is the central building block of the bastion.

The complete bastion, as described above and shown in the screenshots, was built on VMs. The code published here is its **foundation**: Active Directory authentication, per-role Just-In-Time provisioning, and the target inventory.

**Not included in this repository** (they existed in the project on VMs, but are not part of the files published here): the full **WebSocket to SSH relay**, the **asciinema recording** and session replay, the **Fernet secrets vault**, and the **request and approval workflow**. The screenshots in the previous section show these functions in service; the corresponding code is not redistributed here.

> **Cleanup.** IP addresses were replaced with example ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, RFC 5737), account names with generic examples, and passwords and keys with dummy values (`MotDePasse_Exemple`, `change-me-en-prod`). As the original nginx configuration was not in the export, `nginx-pam-portal.conf` is a **reconstituted example**. Adapt it before any use.

## Reproducing this lab

**Prerequisites**: three Debian 12 VMs (access portal, session engine, Linux target server) and an Active Directory domain controller, spread across the three zones behind the two firewalls.

**1. Active Directory.** Create the `PAM` OU and the groups `Admins-PAM`, `Auditeurs-PAM`, `Approbateurs-PAM`, then test accounts in these groups. Adapt `AD_HOST`, `AD_DOMAIN` and `AD_BASE_DN` in [`ldap_auth.py`](code/portail/ldap_auth.py).

**2. Access portal** (access VM):

```bash
cd code/portail
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python seed.py          # creates the SQLite database and the target inventory
uvicorn main:app --host 127.0.0.1 --port 8000
```

The portal then starts at `http://127.0.0.1:8000` and serves the login page. Put it behind nginx ([`config/nginx-pam-portal.conf`](config/nginx-pam-portal.conf)) and make it a service with [`config/pam-portal.service`](config/pam-portal.service) (`/opt/pam-portal`). Check AD authentication with `python test_ldap.py` (requires a real reachable Active Directory).

> **Tested how far?** The portal was launched with these files: `seed.py` does create the database, and the **login page responds** (`GET /` returns 200, `/dashboard` redirects to login without a session). **Authentication itself is not testable without a real Active Directory.** The pinned versions in `requirements.txt` may need a slight adjustment depending on your Python.

**3. Session engine** (session VM): install the dependencies of [`code/session/`](code/session/) and validate SSH access to the target with `test_ssh.py` (fill in the target host and account). This is the building block that, in the complete project, relays the browser's WebSocket to SSH and records the session.

**4. Networking**: apply `interfaces-access-01` and `interfaces-session-01` (with your real addresses) for the three-zone isolation, and check that no direct flow bypasses the session engine.

## Result

The bastion covers the full life cycle of a privileged access: request, approval, supervised session, expiry, then audit. An auditor finds a session and replays it entirely, keystroke by keystroke, after the fact. Secrets stay in the vault, never exposed to the administrator. Network isolation means that a compromise of the admin workstation gives no direct access to the targets.

![Project assessment and outlook](images/bilan.png)
*A functional and demonstrated foundation, with clear paths to greater maturity: infrastructure hardening, finer rights management, portal usability, and audit dashboards.*

## Known limitations

- **SQLite** database: it suits the prototype and a moderate volume of sessions, but a production deployment would target a client-server engine (PostgreSQL) for concurrency and backup.
- Prototype built on VMware: a single instance of each component, no high availability.
- The scope covers SSH and RDP; other administration protocols would remain to be added.

## What this lab teaches

A privileged access is not secured with a single lock but with a chain: identity, authorization limited in time, a secret never revealed, and a trace the user cannot bypass. The session proxy is the most instructive part: recording what happens *inside* an SSH tunnel requires a fine understanding of the protocol, and that is what turns a plain firewall into a real bastion.
