# Dépôts Sauvages - Stop Dépôt Sauvage

Application de signalement des dépôts sauvages destinée aux communes.

## 📑 Sommaire

- [🚀 Démarrage rapide avec Docker](#-démarrage-rapide-avec-docker)
- [🐳 Remarque sur Docker Compose](#-remarque-sur-docker-compose)
- [⚙️ Configuration de l'environnement](#️-configuration-de-lenvironnement)
- [🔧 Installation sans Docker](#-installation-sans-docker)
  - [Backend Django](#backend-django)
  - [Frontend Vue.js](#frontend-vuejs)
- [🗂️ Structure du projet](#️-structure-du-projet)
- [🛠️ Commandes Docker](#️-commandes-docker)
  - [Backend](#backend)
  - [Frontend](#frontend)
  - [Les deux conteneurs](#les-deux-conteneurs)
- [🧪 Tests](#-tests)
- [🔒 Sécurité](#-sécurité)
- [✨ Fonctionnalités](#-fonctionnalités-clés)
- [⚖️ Licence](#️-licence)

---

## ✨ Fonctionnalités

### Mes Procédures

La page "Mes procédures" permet aux utilisateurs connectés de consulter l'état de leurs procédures administratives. Depuis cette interface, ils peuvent suivre les différentes étapes de la procédure, constatation, signature des pièces, notification à l'auteur, décision de poursuites, etc. Il peuvent aussi télécharger des documents préremplis : un rapport de constatation et une lettre d'information.

### Assistant IA (Chatbot)

Un volet latéral d'assistance réglementaire et contextuelle accompagne les agents connectés (qualification d'un dépôt, règles de procédure administrative/pénale, pré-remplissage de brouillons de constatation) dans le strict respect du principe Zero-PII.

- Documentation technique complète : [backend/chatbot/README.md](./backend/chatbot/README.md)
- Architecture & garanties sécurité / RGPD : [docs/assistant-ia-securite.md](./docs/assistant-ia-securite.md)

## 🚀 Démarrage rapide avec Docker

Lancez le projet en local à l'aide de Docker et Docker Compose V2 :

```bash
git clone https://github.com/your-username/depots-sauvages.git
cd depots-sauvages

docker compose up --build
```

Accès local :

- Frontend : [http://localhost:5173](http://localhost:5173)
- Backend : [http://localhost:8000](http://localhost:8000)
- Admin : [http://localhost:8000/admin/](http://localhost:8000/admin/)
  - utilisateur : admin
  - mot de passe : admin

- API : [http://localhost:8000/api/](http://localhost:8000/api/)

---

## 🐳 Remarque sur Docker Compose

Ce projet nécessite Docker Compose V2. Si vous utilisez Docker Compose V1, vous pouvez rencontrer des problèmes à la compilation.
Vérifiez votre version :

```bash
docker-compose --version  # V1 format
docker compose --version  # V2 format
```

### Si vous utilisez Docker Compose V1

Nous recommandons de faire une montée de version vers Docker Compose V2.
Sinon, vous pouvez utiliser cette commande :

```bash
docker-compose up --build
```

---

## ⚙️ Configuration de l'environnement

Copiez le fichier d'exemple :

```bash
cp .env.example .env
```

Note: Le fichier `.env` contient des variables pour Django et Vite. Les variables préfixées `VITE_` sont utilisées côté frontend.

### 🔍 SEO, indexation et moteurs de recherche

Afin d'éviter que les environnements de test, de développement et de staging ne soient indexés par les moteurs de recherche :

- **robots.txt dynamique** : Servi à l'adresse `/robots.txt`, il interdit le crawling de l'ensemble du site (`Disallow: /`) si la variable d'environnement `ENV_NAME` est différente de `prod`.

- **Middleware d'en-tête de non-indexation (`StagingNoIndexMiddleware`)** : Si `ENV_NAME` est différent de `prod`, le serveur Django ajoute automatiquement l'en-tête HTTP `X-Robots-Tag: noindex, nofollow` à toutes les réponses.

---

## 🔧 Installation sans Docker

### Pré-requis

- Python 3.8+
- pipenv
- Node.js 20+ et Yarn
- PostgreSQL en prod
- SQLite en dev local

### 🔧 Configuration du Backend

1. Installez les dépendances avec pipenv :

```bash
pipenv install
```

2. Activez l’environnement virtuel :

```bash
pipenv shell
```

3. Exécutez les migrations :

```bash
python manage.py migrate
```

4. Chargez les données initiales de configuration ProConnect (habilitations par défaut) :

```bash
python manage.py loaddata proconnect_access_config
```

5. (Optionnel en local) Chargez l'échantillon d'entités publiques locales Sirene pour tester ProConnect hors-ligne :

```bash
python manage.py loaddata sample_public_entities
```

> **Autonomie vis-à-vis de l'API externe (Production) :**
> Pour pré-remplir ou mettre à jour la base locale avec l'ensemble des entités publiques françaises (catégories juridiques `7xxx` : communes, EPCI, départements, régions, CCAS...), lancez la commande d'import :
>
> ```bash
> python manage.py import_sirene_public
> ```
>
> Vous pouvez également spécifier un fichier local CSV/ZIP téléchargé :
>
> ```bash
> python manage.py import_sirene_public --file=/chemin/vers/StockUniteLegale_utf8.zip
> ```

6. Créez un super-utilisateur si nécessaire :

```bash
python manage.py createsuperuser
```

7. Lancez le serveur de développement :

```bash
python manage.py runserver
```

8. _(Optionnel en local, géré par le Procfile sur Scalingo)_ Traitement des tâches asynchrones (`django-tasks`) :

Le projet utilise `django-tasks` avec plusieurs files d'attente (`default`, `emails`, `documents`).

- En local avec `backend.settings.local`, les tâches s'exécutent par défaut en mode synchrone (`ImmediateBackend`).
- En staging/production ou pour tester le worker asynchrone avec base de données, lancez le worker en précisant toutes les files :

```bash
python manage.py db_worker --queue-name default,emails,documents
```

> [!IMPORTANT]
> Sur **Scalingo**, ce worker est lancé via le `Procfile` (`scripts/start_worker.sh`).
> Assurez-vous que l'argument `--queue-name default,emails,documents` écoute bien **toutes** les files, notamment `emails`, sinon les e-mails transactionnels (ex: demandes d'accès ProConnect) resteront bloqués en statut `READY` dans la base de données sans être envoyés.

### ✉️ Configuration des e-mails (Brevo)

Par défaut en développement local, Django utilise la console (`anymail.backends.console.EmailBackend`). Pour envoyer de vrais e-mails via Brevo en local ou sur les environnements déployés, assurez-vous de configurer dans le `.env` :

```dotenv
EMAIL_BACKEND=anymail.backends.brevo.EmailBackend
BREVO_API_KEY=xkeysib-xxxx...
BREVO_SENDER_DOMAIN=stopdepotsauvage.beta.gouv.fr
DEFAULT_FROM_EMAIL="Stop Dépôt Sauvage <contact@stopdepotsauvage.beta.gouv.fr>"
```

> [!NOTE]
> L'adresse IP de votre machine de dev ou les plages IP Outscale de Scalingo doivent être préalablement autorisées dans votre console de sécurité Brevo (_Authorized IPs_).

### 🔧 Configuration du Frontend (Vue.js)

1. Accédez au répertoire `frontend` :

```bash
cd frontend
```

2. Installez les dépendances :

```bash
yarn install
```

3. Lancez le serveur de développement :

```bash
yarn dev
```

Le frontend Vue.js sera désormais accessible à l’adresse : [http://localhost:5173](http://localhost:5173)

---

## 🗂️ Structure du projet

```
depots-sauvages/
├── backend/             # Django backend
│   ├── settings/        # Django configuration
│   ├── chatbot/         # Assistant IA (RAG, streaming SSE, Zero-PII) — voir backend/chatbot/README.md
│   ├── constatations/   # Gestion des constatations de dépôts sauvages
│   ├── procedures/      # Suivi des procédures administratives et pénales
│   └── urls.py          # URL principale de configuration
├── frontend/            # Vue.js front-end
├── static/              # Fichiers statiques Django servis sous /static/ (collectstatic)
├── whitenoise_static/   # Fichiers statiques servis directement à la racine / par WhiteNoise
├── scripts/             # Scripts utilitaires
├── documents/           # Documents générés
```

### 📁 Fichiers statiques : `static/` vs `whitenoise_static/`

- **`static/`** (`STATICFILES_DIRS`) : assets classiques collectés par Django (`collectstatic`) et servis sous `/static/` avec hashing de cache (images, illustrations, etc.).
- **`whitenoise_static/`** (`WHITENOISE_ROOT`) : fichiers purement statiques devant être servis **directement à la racine `/`** en HTTP 200 par WhiteNoise, sans hashing ni routage Django (favicons, `manifest.webmanifest`, et tout futur fichier racine comme `.well-known/security.txt`).
  - Les fichiers dynamiques à la racine (`robots.txt`, `sitemap.xml`) restent quant à eux gérés par des vues Django dans `backend/urls.py`.

---

## 📘 Conventions de langue

Ce projet est francophone et s'adresse à des utilisateurs finaux en France.
Pour assurer la lisibilité et la cohérence, nous appliquons les règles suivantes :

- Le code technique en anglais : fonctions, classes, composants UI réutilisables, commentaires.

- La logique métier en français : modèles de données, noms de composants liés aux procédures administratives, messages utilisateur : en français.

- L'interface utilisateur et la documentation fonctionnelle sont en français.

- Les commentaires dans le code sont en anglais.

- Les PRs et leurs descriptions sont en français.

Certaines notions intermédiaires comme « étape » peuvent relever du métier ou de la technique. Ici, nous utilisons « EtapeXForm.vue » (et non « StepXForm.vue ») car ces étapes correspondent à des phases du parcours utilisateur, et non à des composants techniques abstraits.

---

## 🧪 Tests

Pour plus de détails sur la stratégie de test et les commandes d'exécution, consultez le fichier [testing.md](./docs/testing.md).

---

## 🔒 Sécurité

Pour en savoir plus sur notre politique de sécurité et notre auto-évaluation de robustesse (XSS, CSP, rate-limiting, etc.), veuillez consulter le fichier [SECURITY.md](./SECURITY.md).

---

## 🛠️ Commandes Docker

### Conteneur backend

```bash
# Démarrer le serveur de développement
docker compose up backend

# Lancer Gunicorn pour une exécution proche de la production
docker compose run --rm backend gunicorn

# Exécuter des commandes Django
docker compose run --rm backend python manage.py [commande]

# Exemple : créer un superutilisateur
docker compose run --rm backend python manage.py createsuperuser

# Ouvrir un shell bash dans le conteneur
docker compose run --rm backend sh

```

### 🎨 Conteneur Frontend

```bash
# Démarrer le serveur de développement
docker compose up frontend

# Construire l'application pour la production
docker compose run --rm frontend build

# Lancer le serveur de prévisualisation
docker compose run --rm frontend preview

# Exécuter une commande yarn
docker compose run --rm frontend yarn [commande]

# Ouvrir un shell dans le conteneur
docker compose run --rm frontend sh
```

### Lancer les deux conteneurs

```bash
# Démarrer les deux conteneurs
docker compose up

# Construire et démarrer les deux conteneurs
docker compose up --build

# Arrêter tous les conteneurs
docker compose down
```

---

## ⚖️ Licence

Ce projet est sous licence libre **GNU Affero General Public License v3 (AGPL-3.0)**. Pour plus de détails, veuillez consulter le fichier [LICENSE.md](file:///home/sylvain/Dev/depots-sauvages/LICENSE.md) à la racine du dépôt.
