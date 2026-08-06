# Fédération de Danse - Annuaire

Annuaire des structures de danse en France. Application web pour rechercher et filtrer les structures de danse selon les disciplines enseignées.

## 🚀 Démarrage rapide (développement local)

### Prérequis
- Node.js 18+ (avec npm ou pnpm)
- Git

### Installation

```bash
cd ~/Developer/federationdedanse
npm install
```

### Configuration locale

Créer un fichier `.env.local` :

```bash
cp .env.example .env.local
```

Les valeurs par défaut :
- `FEDERATION_PASSWORD=ffdanse2026`
- `FEDERATION_SECRET=secret-key-12345`

### Lancer le serveur de développement

```bash
npm run dev
```

Accédez à : http://localhost:3000

**Clé d'accès** : `ffdanse2026`

### Structu fichiers CSV

Le fichier CSV doit être placé dans `public/data/structures.csv` avec cette structure :

```
nom;statut;type;adresse;code_postal;ville;email;telephone;site_web;latitude;longitude;saison;danses;familles_de_danses;url_fiche;slug
```

Les colonnes utilisées par l'app :
- `nom` (colonne 0)
- `adresse` (colonne 3)
- `code_postal` (colonne 4)
- `ville` (colonne 5)
- `email` (colonne 6)
- `telephone` (colonne 7)
- `site_web` (colonne 8)
- `latitude` (colonne 9)
- `longitude` (colonne 10)
- `danses` (colonne 12)

## 🎯 Fonctionnalités

- ✅ **Recherche multi-danse** : Sélectionnez plusieurs danses avec logique ET (une structure doit pratiquer TOUTES les danses sélectionnées)
- ✅ **Filtrage par département** : Limitez la recherche à un département
- ✅ **Export CSV** : Téléchargez les résultats de recherche en CSV
- ✅ **Sélection de fichier** : Choisissez entre plusieurs versions du CSV (historisation)
- ✅ **Authentification simple** : Clé d'accès configurable
- ✅ **Responsive** : Design adapté mobile, tablette, desktop

## 📋 API Endpoints

### `POST /api/auth`
Authentification avec la clé d'accès

**Body** :
```json
{ "password": "ffdanse2026" }
```

**Response** :
```json
{ "token": "base64_encoded_token" }
```

### `GET /api/dances`
Liste toutes les danses uniques du CSV

**Response** :
```json
{ "dances": ["Bachata", "Classique", "Hip Hop", ...] }
```

### `POST /api/search`
Recherche les structures selon les danses et le département

**Body** :
```json
{
  "dances": ["Rock", "Tango Argentin"],
  "department": "33",
  "filename": "structures.csv"
}
```

**Response** :
```json
{
  "results": [
    {
      "n": "nom_structure",
      "a": "adresse",
      "cp": "code_postal",
      "v": "ville",
      "e": "email",
      "t": "telephone",
      "w": "site_web",
      "lat": 43.6,
      "lon": 7.2,
      "d": ["Rock", "Tango Argentin"]
    }
  ]
}
```

### `POST /api/export`
Génère un CSV avec les résultats de recherche

**Body** :
```json
{
  "results": [...],
  "dances": ["Rock"]
}
```

**Response** : Fichier CSV avec UTF-8 BOM

### `GET /api/available-dates`
Liste les fichiers CSV disponibles (pour l'historisation)

**Response** :
```json
{
  "dates": [
    {
      "filename": "structures.csv",
      "date": "Dernier (en ligne)",
      "timestamp": "99999999"
    },
    {
      "filename": "structures_20260801.csv",
      "date": "2026-08-01",
      "timestamp": "20260801"
    }
  ]
}
```

### `GET /api/csv-info`
Retourne l'URL du CSV complet

**Response** :
```json
{ "url": "/data/structures.csv" }
```

## 🔧 Build pour production

```bash
npm run build
npm start
```

## 🌐 Déploiement sur Vercel

### 1. Créer un repo GitHub

```bash
cd ~/Developer/federationdedanse
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/christophetarillon/federationdedanse.git
git push -u origin main
```

### 2. Importer le repo dans Vercel

1. Allez sur https://vercel.com/new
2. Connectez votre compte GitHub
3. Importez le repo `federationdedanse`
4. Configurez :
   - **Root Directory** : `.` (racine du projet)
   - **Framework** : Next.js
   - **Build Command** : `npm run build`
   - **Output Directory** : `.next`

### 3. Ajouter les variables d'environnement Vercel

Dans **Settings → Environment Variables** :

```
FEDERATION_PASSWORD = votre-cle-secrete
FEDERATION_SECRET = secret-key-12345
```

### 4. Déployer

Vercel déploiera automatiquement la branche `main`.

**URL de déploiement** : `https://federationdedanse.vercel.app` (ou votre domaine personnalisé)

## 📅 Mise à jour des données (automatisation)

### Option 1 : Scraper Python (local)

Créer `recuperer_structures.py` pour scraper le site FFDanse et générer le CSV.

Placer le fichier `structures.csv` dans `public/data/`.

### Option 2 : GitHub Actions (recommandé pour Vercel)

Créer `.github/workflows/update-data.yml` :

```yaml
name: Mise à jour mensuelle des données

on:
  schedule:
    - cron: '0 2 1 * *'  # 1er du mois à 2h du matin (UTC)
  workflow_dispatch:

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          python -m pip install playwright
          python -m playwright install chromium
      
      - name: Fetch data from FFDanse
        run: |
          python recuperer_structures.py
      
      - name: Commit and push
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git add public/data/structures.csv
          git commit -m "chore: mise à jour des données" || echo "No changes"
          git push
      
      - name: Redeploy on Vercel
        env:
          VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}
          VERCEL_PROJECT_ID: ${{ secrets.VERCEL_PROJECT_ID }}
          VERCEL_ORG_ID: ${{ secrets.VERCEL_ORG_ID }}
        run: |
          curl -X POST "https://api.vercel.com/v13/deployments" \
            -H "Authorization: Bearer $VERCEL_TOKEN" \
            -H "Content-Type: application/json" \
            -d "{\"projectId\": \"$VERCEL_PROJECT_ID\", \"orgId\": \"$VERCEL_ORG_ID\"}"
```

Configurer les secrets GitHub :
1. **VERCEL_TOKEN** : https://vercel.com/account/tokens
2. **VERCEL_PROJECT_ID** : Dans Vercel → Project Settings
3. **VERCEL_ORG_ID** : Dans Vercel → Team Settings

## 📝 Fichiers clés

- `src/app/page.tsx` - Page d'accueil avec login
- `src/components/Login.tsx` - Formulaire d'authentification
- `src/components/Search.tsx` - Interface de recherche
- `src/app/api/` - Endpoints API
- `public/data/structures.csv` - Données (CSV)
- `vercel.json` - Configuration Vercel
- `next.config.mjs` - Configuration Next.js

## 🤝 Contribution

Les contributions sont les bienvenues. Créez une pull request avec vos modifications.

## 📄 Licence

MIT

---

**Support** : Pour toute question, contactez christophetarillon@gmail.com
