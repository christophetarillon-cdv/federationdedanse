#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Récupère l'annuaire des structures affiliées à la FFDanse et l'enregistre en CSV.

Source : https://www.ffdanse.fr/trouver-une-structure

Le site est une application Next.js qui interroge une API JSON. On ne lit donc pas
le HTML : on récupère directement les données structurées, en deux temps.

  Étape 1 — la liste (api.ffdanse.fr/companies/search-club)
      Nom, ville, code postal et danses, 50 structures par page.

  Étape 2 — les fiches détaillées (une par structure)
      Adresse complète, coordonnées GPS, site web, email, téléphone.

L'ensemble du site est protégé par un contrôle anti-robot en JavaScript : un script
Python classique reçoit une page de contrôle au lieu des données. On pilote donc un
vrai navigateur Chromium avec Playwright, qui franchit ce contrôle normalement, et
on lance les requêtes depuis la page elle-même.

Le script garde deux fichiers de cache. Si tu l'interromps (Ctrl+C) ou s'il plante,
relance-le : il reprend là où il s'était arrêté au lieu de tout refaire.

Usage :
    ./.venv/bin/python recuperer_structures.py

Options :
    --refaire        ignore le cache et repart de zéro
    --limite N       ne traite que les N premières structures (pour tester)
    --visible        affiche le navigateur au lieu de le garder invisible
"""

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

# --------------------------------------------------------------------------
# Réglages
# --------------------------------------------------------------------------

SITE = "https://www.ffdanse.fr"
PAGE_RECHERCHE = f"{SITE}/trouver-une-structure"

PAR_PAGE = 50            # structures par page d'API (50 = ce qu'utilise le site)
TAILLE_LOT = 50          # fiches demandées au navigateur en un aller-retour
CONCURRENCE = 3          # fiches téléchargées en parallèle — au-delà, le serveur refuse
TENTATIVES = 4           # essais par fiche avant abandon, avec attente croissante
PAUSE = 0.5              # pause entre deux lots, en secondes (politesse)

DOSSIER = Path(__file__).resolve().parent
CACHE_LISTE = DOSSIER / "cache_liste.json"
CACHE_FICHES = DOSSIER / "cache_fiches.json"
SORTIE_CSV = DOSSIER / "structures_ffdanse.csv"
SORTIE_CSV_PUBLIC = DOSSIER / "public" / "data" / "structures.csv"

COLONNES = [
    "nom", "statut", "type",
    "adresse", "code_postal", "ville",
    "email", "telephone", "site_web",
    "latitude", "longitude",
    "saison", "danses", "familles_de_danses",
    "url_fiche", "slug",
]


def log(message):
    """Affiche un message immédiatement (sans attendre la fin du script)."""
    print(message, flush=True)


# --------------------------------------------------------------------------
# Code JavaScript exécuté dans la page
# --------------------------------------------------------------------------

# Ces fetch tournent DANS la page : ils héritent des cookies obtenus au chargement,
# ce qui leur permet de passer le contrôle anti-robot.

JS_PAGE_DE_LISTE = """
async ({ parPage, numero }) => {
    const url = `https://api.ffdanse.fr/companies/search-club`
              + `?itemsPerPage=${parPage}&page=${numero}`;
    const reponse = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!reponse.ok) throw new Error('HTTP ' + reponse.status);
    return await reponse.json();
}
"""

JS_LOT_DE_FICHES = """
async ({ buildId, slugs, concurrence, tentatives }) => {
    const resultats = {};
    let index = 0;

    const attendre = (ms) => new Promise((suite) => setTimeout(suite, ms));

    // Au-delà d'un certain débit, le serveur refuse les requêtes. On réessaie
    // alors en espaçant de plus en plus (1 s, 2 s, 4 s...) avant d'abandonner.
    async function recupererUne(slug) {
        const url = `/_next/data/${buildId}/fr/structures/`
                  + `${slug}.json?structure=${encodeURIComponent(slug)}`;

        for (let essai = 0; essai < tentatives; essai++) {
            try {
                const reponse = await fetch(url, { headers: { Accept: 'application/json' } });
                if (reponse.status === 404) return null;   // structure retirée : inutile d'insister
                if (reponse.ok) {
                    const donnees = await reponse.json();
                    return (donnees.pageProps && donnees.pageProps.structure) || null;
                }
            } catch (erreur) {
                // erreur réseau : on retente comme pour un refus du serveur
            }
            if (essai < tentatives - 1) await attendre(1000 * Math.pow(2, essai));
        }
        return null;
    }

    async function ouvrier() {
        while (index < slugs.length) {
            const slug = slugs[index++];
            resultats[slug] = await recupererUne(slug);
        }
    }

    await Promise.all(Array.from({ length: concurrence }, ouvrier));
    return resultats;
}
"""


# --------------------------------------------------------------------------
# Récupération
# --------------------------------------------------------------------------

def ouvrir_le_site(playwright, visible):
    """Ouvre le navigateur sur la page de recherche et franchit le contrôle anti-robot.

    Retourne (navigateur, page, build_id). Le `build_id` identifie la version du site
    déployée ; il est nécessaire pour construire l'URL des fiches détaillées et change
    à chaque mise en ligne d'une nouvelle version.
    """
    navigateur = playwright.chromium.launch(headless=not visible)
    contexte = navigateur.new_context(locale="fr-FR")
    page = contexte.new_page()
    # Un lot de fiches peut être long quand le serveur ralentit et qu'on réessaie.
    page.set_default_timeout(600_000)

    log("Ouverture du site (franchissement du contrôle anti-robot)...")
    page.goto(PAGE_RECHERCHE, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(4_000)  # laisse le temps au contrôle de s'exécuter

    build_id = page.evaluate("() => window.__NEXT_DATA__ && window.__NEXT_DATA__.buildId")
    if not build_id:
        navigateur.close()
        raise RuntimeError(
            "Impossible de lire l'identifiant de version du site. "
            "La structure du site a peut-être changé, ou le contrôle anti-robot a bloqué."
        )

    log(f"Version du site : {build_id}")
    return navigateur, page, build_id


def recuperer_liste(page):
    """Parcourt toutes les pages de l'API de recherche."""
    structures = []
    numero = 1

    while True:
        try:
            lot = page.evaluate(JS_PAGE_DE_LISTE, {"parPage": PAR_PAGE, "numero": numero})
        except Exception as erreur:
            log(f"  ! Erreur sur la page {numero} : {erreur} — nouvelle tentative dans 5 s")
            time.sleep(5)
            lot = page.evaluate(JS_PAGE_DE_LISTE, {"parPage": PAR_PAGE, "numero": numero})

        if not lot:
            break

        structures.extend(lot)
        log(f"  page {numero:>3} : {len(lot):>3} structures  (total {len(structures)})")

        if len(lot) < PAR_PAGE:
            break  # page incomplète = dernière page

        numero += 1
        time.sleep(PAUSE)

    return structures


def recuperer_fiches(page, build_id, slugs, deja_connues):
    """Récupère les fiches manquantes, par lots, avec sauvegarde régulière."""
    fiches = dict(deja_connues)
    a_faire = [s for s in slugs if s not in fiches]

    if not a_faire:
        log("Toutes les fiches sont déjà en cache.")
        return fiches

    log(f"Récupération de {len(a_faire)} fiches ({len(fiches)} déjà en cache)...")
    debut = time.time()
    echecs = 0

    try:
        for depart in range(0, len(a_faire), TAILLE_LOT):
            lot = a_faire[depart:depart + TAILLE_LOT]

            resultats = page.evaluate(JS_LOT_DE_FICHES, {
                "buildId": build_id,
                "slugs": lot,
                "concurrence": CONCURRENCE,
                "tentatives": TENTATIVES,
            })

            for slug in lot:
                fiche = resultats.get(slug)
                if fiche:
                    fiches[slug] = fiche
                else:
                    echecs += 1

            ecrire_json(CACHE_FICHES, fiches)

            traitees = depart + len(lot)
            vitesse = traitees / max(time.time() - debut, 1)
            restant = (len(a_faire) - traitees) / max(vitesse, 0.01)
            log(f"  {traitees}/{len(a_faire)} fiches"
                f"  ({echecs} échecs, ~{restant / 60:.0f} min restantes)")

            time.sleep(PAUSE)

    except KeyboardInterrupt:
        ecrire_json(CACHE_FICHES, fiches)
        log("\nInterrompu. Le cache est sauvegardé : relance le script pour reprendre.")
        sys.exit(1)

    log(f"  terminé : {len(fiches)} fiches en cache, {echecs} échecs.")

    if echecs > len(a_faire) * 0.5:
        log("  ! Beaucoup d'échecs : la version du site a peut-être changé en cours de route.")
        log("    Supprime cache_liste.json et relance pour repartir sur la version à jour.")

    return fiches


# --------------------------------------------------------------------------
# Mise à plat des données et écriture du CSV
# --------------------------------------------------------------------------

def dedupliquer(structures):
    """Écarte les structures renvoyées plusieurs fois par l'API, en gardant la première."""
    vues, resultat = set(), []
    for structure in structures:
        slug = structure.get("slug")
        if not slug or slug in vues:
            continue
        vues.add(slug)
        resultat.append(structure)
    return resultat


def sans_doublons(valeurs):
    """Déduplique en conservant l'ordre d'apparition."""
    vus, resultat = set(), []
    for valeur in valeurs:
        if valeur and valeur not in vus:
            vus.add(valeur)
            resultat.append(valeur)
    return resultat


def extraire_danses(source):
    """Retourne (saison, danses, familles) pour la saison la plus récente.

    Le champ `affiliations` est tantôt une liste, tantôt un dictionnaire indexé
    selon l'endpoint : on gère les deux.
    """
    affiliations = source.get("affiliations") or []
    if isinstance(affiliations, dict):
        affiliations = list(affiliations.values())
    affiliations = [a for a in affiliations if isinstance(a, dict)]
    if not affiliations:
        return "", "", ""

    recente = max(affiliations, key=lambda a: str(a.get("season") or ""))

    danses, familles = [], []
    for entree in recente.get("affiliationDances") or []:
        danse = (entree or {}).get("dance") or {}
        danses.append(danse.get("title"))
        for famille in danse.get("subDanceFamilies") or []:
            familles.append((famille or {}).get("title"))

    return (
        recente.get("season") or "",
        " | ".join(sans_doublons(danses)),
        " | ".join(sans_doublons(familles)),
    )


def assembler_adresse(fiche):
    morceaux = [fiche.get(champ) for champ in ("address1", "address2", "address3")]
    return ", ".join(m.strip() for m in morceaux if m and m.strip())


def normaliser_url(url):
    """Ajoute https:// aux URLs sans protocole."""
    if not url:
        return ""
    url = url.strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return f"https://{url}"


def construire_ligne(resume, fiche):
    """Fusionne la donnée de liste et la fiche détaillée en une ligne de CSV.

    La fiche fait autorité quand elle est disponible ; le résumé sert de repli
    pour les structures dont la fiche n'a pas pu être récupérée.
    """
    source = fiche or {}
    slug = resume.get("slug") or source.get("slug") or ""
    saison, danses, familles = extraire_danses(source if fiche else resume)

    return {
        "nom": source.get("name") or resume.get("name") or "",
        "statut": source.get("status") or resume.get("status") or "",
        "type": source.get("type") or "",
        "adresse": assembler_adresse(source),
        "code_postal": source.get("zipcode") or resume.get("zipcode") or "",
        "ville": source.get("city") or resume.get("city") or "",
        "email": source.get("email") or "",
        "telephone": source.get("phone") or "",
        "site_web": normaliser_url(source.get("website") or ""),
        "latitude": source.get("latitude") if source.get("latitude") is not None else "",
        "longitude": source.get("longitude") if source.get("longitude") is not None else "",
        "saison": saison,
        "danses": danses,
        "familles_de_danses": familles,
        "url_fiche": f"{SITE}/structures/{slug}" if slug else "",
        "slug": slug,
    }


def ecrire_csv(lignes):
    # Sauvegarde avec date dans le nom: structures_ffdanse_20260806.csv
    date_str = datetime.now().strftime("%Y%m%d")
    sortie_csv_datee = DOSSIER / f"structures_ffdanse_{date_str}.csv"

    # utf-8-sig : ajoute une marque d'encodage pour qu'Excel affiche bien les accents.
    # delimiter=";" : séparateur attendu par Excel en configuration française.
    with open(sortie_csv_datee, "w", newline="", encoding="utf-8-sig") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=COLONNES, delimiter=";")
        writer.writeheader()
        writer.writerows(lignes)

    # Crée aussi un lien vers la dernière version pour la compatibilité
    if SORTIE_CSV.exists():
        SORTIE_CSV.unlink()
    SORTIE_CSV.symlink_to(sortie_csv_datee.name)

    # Copie aussi dans public/data/ pour le site web
    SORTIE_CSV_PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE_CSV_PUBLIC, "w", newline="", encoding="utf-8-sig") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=COLONNES, delimiter=";")
        writer.writeheader()
        writer.writerows(lignes)

    return sortie_csv_datee


# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------

def lire_json(chemin, defaut):
    if not chemin.exists():
        return defaut
    try:
        with open(chemin, encoding="utf-8") as fichier:
            return json.load(fichier)
    except (json.JSONDecodeError, OSError):
        return defaut


def ecrire_json(chemin, donnees):
    provisoire = chemin.with_suffix(".tmp")
    with open(provisoire, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, ensure_ascii=False)
    provisoire.replace(chemin)  # remplacement atomique : pas de cache tronqué


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------

def main():
    analyseur = argparse.ArgumentParser(description="Annuaire des structures FFDanse vers CSV.")
    analyseur.add_argument("--refaire", action="store_true",
                           help="ignore le cache et repart de zéro")
    analyseur.add_argument("--limite", type=int, metavar="N",
                           help="ne traite que les N premières structures (pour tester)")
    analyseur.add_argument("--visible", action="store_true",
                           help="affiche le navigateur au lieu de le garder invisible")
    options = analyseur.parse_args()

    if options.refaire:
        for chemin in (CACHE_LISTE, CACHE_FICHES):
            chemin.unlink(missing_ok=True)
        log("Cache effacé.")

    debut = time.time()
    cache_liste = lire_json(CACHE_LISTE, None)
    cache_fiches = lire_json(CACHE_FICHES, {})

    with sync_playwright() as playwright:
        navigateur, page, build_id = ouvrir_le_site(playwright, options.visible)
        try:
            # --- Étape 1 : la liste ---
            if cache_liste and cache_liste.get("structures") \
                    and cache_liste.get("build_id") == build_id:
                structures = cache_liste["structures"]
                log(f"Liste reprise du cache : {len(structures)} structures.")
            else:
                if cache_liste:
                    log("Le site a été mis à jour depuis la dernière fois : liste rechargée.")
                    cache_fiches = {}  # les anciennes fiches viennent d'une autre version
                structures = recuperer_liste(page)
                ecrire_json(CACHE_LISTE, {"build_id": build_id, "structures": structures})
                log(f"Liste complète : {len(structures)} structures.")

            avant = len(structures)
            structures = dedupliquer(structures)
            if len(structures) < avant:
                log(f"{avant - len(structures)} doublon(s) écarté(s) : "
                    f"{len(structures)} structures distinctes.")

            if options.limite:
                structures = structures[:options.limite]
                log(f"Limité aux {len(structures)} premières structures.")

            # --- Étape 2 : les fiches ---
            slugs = [s.get("slug") for s in structures if s.get("slug")]
            fiches = recuperer_fiches(page, build_id, slugs, cache_fiches)
        finally:
            navigateur.close()

    # --- Étape 3 : le CSV ---
    lignes = [construire_ligne(s, fiches.get(s.get("slug"))) for s in structures]
    lignes.sort(key=lambda ligne: (ligne["nom"] or "").lower())
    fichier_genere = ecrire_csv(lignes)

    avec_adresse = sum(1 for l in lignes if l["adresse"])
    avec_email = sum(1 for l in lignes if l["email"])
    avec_tel = sum(1 for l in lignes if l["telephone"])

    log("")
    log(f"Fichier écrit : {fichier_genere}")
    log(f"  {len(lignes)} structures")
    log(f"  {avec_adresse} avec adresse, {avec_email} avec email, {avec_tel} avec téléphone")
    log(f"  durée : {time.time() - debut:.0f} s")


if __name__ == "__main__":
    main()
