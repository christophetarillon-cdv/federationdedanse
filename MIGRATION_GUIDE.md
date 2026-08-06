# Guide de Migration : FFDanse → Fédération de Danse (Projet Séparé)

Ce guide explique comment passer de l'ancienne application FFDanse (dans `cdv-app/apps/ffdanse-web`) à la nouvelle application **Fédération de Danse** indépendante.

## 📁 Changements de structure

### Avant (dans cdv-app)
```
~/Developer/cdv-app/
└── apps/
    └── ffdanse-web/
        ├── src/
        ├── public/
        ├── package.json
        └── vercel.json
```

### Après (nouveau projet)
```
~/Developer/federationdedanse/
├── src/
├── public/
├── package.json
├── vercel.json
└── README.md
```

## 🔄 Migration locale

### 1. Cloner/Initialiser le nouveau projet

```bash
cd ~/Developer/federationdedanse
npm install
```

### 2. Copier les données CSV

Si vous aviez des données dans `cdv-app/apps/ffdanse-web/public/data/structures.csv` :

```bash
cp ~/Developer/cdv-app/apps/ffdanse-web/public/data/structures.csv \
   ~/Developer/federationdedanse/public/data/structures.csv
```

### 3. Tester localement

```bash
npm run dev
```

Accédez à : http://localhost:3000

## 🌐 Migration sur Vercel

### Étape 1 : Créer un nouveau repo GitHub

```bash
cd ~/Developer/federationdedanse
git init
git add .
git commit -m "Initial commit: Fédération de Danse project"
git remote add origin https://github.com/christophetarillon/federationdedanse.git
git branch -M main
git push -u origin main
```

### Étape 2 : Créer un nouveau projet Vercel

1. Allez sur https://vercel.com/new
2. Sélectionnez "Import Git Repository"
3. Connectez le repo `federationdedanse`
4. Configurez :
   - **Root Directory** : `.`
   - **Framework** : Next.js
   - **Build Command** : `npm run build`
   - **Output Directory** : `.next`

### Étape 3 : Configurer l'environnement

Dans **Settings → Environment Variables** (nouveau projet Vercel) :

```
FEDERATION_PASSWORD = (votre clé secrète)
FEDERATION_SECRET = secret-key-12345
```

### Étape 4 : Première mise à jour des données

Option A : Copier le fichier depuis cdv-app
```bash
cp ~/Developer/cdv-app/apps/ffdanse-web/public/data/structures.csv \
   ~/Developer/federationdedanse/public/data/structures.csv
git add public/data/structures.csv
git commit -m "Add initial FFDanse data"
git push
```

Option B : Récréer avec un scraper Python (voir README.md)

Vercel redéploiera automatiquement.

## 🔐 Changements de noms

L'application utilise maintenant `federation_*` au lieu de `ffdanse_*` :

| Élément | Avant | Après |
|---------|-------|-------|
| localStorage key | `ffdanse_token` | `federation_token` |
| Env var password | `FFDANSE_PASSWORD` | `FEDERATION_PASSWORD` |
| Env var secret | `FFDANSE_SECRET` | `FEDERATION_SECRET` |
| CSV filename | `ffdanse_*.csv` | `federation_*.csv` |
| API env var | `@ffdanse_password` | `@federation_password` |

## ⚙️ Configuration GitHub Actions

Si vous utilisiez l'automatisation mensuelle (cdv-app), adaptez le workflow pour le nouveau repo :

**Créer** `.github/workflows/update-data.yml` dans `federationdedanse` :

```yaml
name: Mise à jour mensuelle des données

on:
  schedule:
    - cron: '0 2 1 * *'
  workflow_dispatch:

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          python -m pip install playwright
          python -m playwright install chromium
      
      - name: Fetch data from FFDanse
        run: python recuperer_structures.py
      
      - name: Commit and push
        run: |
          git config --local user.email "action@github.com"
          git config --local user.name "GitHub Action"
          git add public/data/structures.csv
          git commit -m "chore: mise à jour des données" || true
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

Puis configurer les secrets GitHub :
- `VERCEL_TOKEN` : https://vercel.com/account/tokens
- `VERCEL_PROJECT_ID` : Dans Vercel → Project Settings → Project ID
- `VERCEL_ORG_ID` : Dans Vercel → Team Settings → Team ID

## ✅ Points de vérification

- [ ] Nouveau repo GitHub créé (`federationdedanse`)
- [ ] Données CSV copiées dans `public/data/`
- [ ] Nouveau projet Vercel créé
- [ ] Variables d'environnement configurées (FEDERATION_PASSWORD)
- [ ] Premier déploiement réussi
- [ ] Login fonctionne (clé d'accès)
- [ ] Recherche fonctionne (au moins une danse)
- [ ] Export CSV fonctionne
- [ ] GitHub Actions configurés (optionnel)

## 🗑️ Nettoyage (optionnel)

Une fois la migration complète et validée sur Vercel :

1. Archiver l'ancien projet `cdv-app/apps/ffdanse-web` (optionnel)
2. Mettre à jour les liens/documentation pour pointer vers le nouveau projet

## 📞 Aide

Pour toute question sur la migration :
1. Consultez le README.md du nouveau projet
2. Vérifiez les logs Vercel (Deployments → Logs)
3. Consultez les logs GitHub Actions pour les erreurs de scraping

---

**Date de création** : 2026-08-06  
**Version** : 1.0
