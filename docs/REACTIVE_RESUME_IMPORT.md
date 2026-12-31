# Reactive Resume : source unique du parcours

L'export JSON complet de Reactive Resume est la seule source éditoriale des données professionnelles. Tu le conserves en dehors du dépôt public. Le générateur extrait les rubriques utiles et crée `profile.public.json`, une projection filtrée automatiquement. Tu n'as pas à maintenir ce fichier manuellement.

## Importer ou actualiser le profil public

Télécharge l'export JSON depuis Reactive Resume et garde-le dans un emplacement privé, par exemple `~/Documents/CV/` ou `~/Téléchargements/`.

Depuis la racine du dépôt :

```bash
python3 scripts/import_reactive_resume.py ~/Documents/CV/reactive-resume-export.json
```

Le script lit le fichier source sans le modifier et génère `profile.public.json`. Les règles GitHub existantes (`projects.featured`, `projects.excluded`, découverte automatique, limite de projets) sont conservées lors d'un nouvel import.

Valider sans écrire :

```bash
python3 scripts/import_reactive_resume.py ~/Documents/CV/reactive-resume-export.json --check
```

Générer un aperçu dans un fichier temporaire :

```bash
python3 scripts/import_reactive_resume.py ~/Documents/CV/reactive-resume-export.json \
  --output /tmp/profile.public.preview.json
```

## Données extraites

- Identité professionnelle et titre (`basics.name`, `basics.headline`).
- Adresse e-mail de contact (`basics.email`), publiée sous forme de lien `mailto:`.
- Résumé visible.
- Expériences, entreprises, périodes, descriptions et sous-rôles.
- Formations, certifications, compétences et mots-clés.
- Langues, projets, distinctions et publications visibles.
- Liens HTTP(S) issus des sites et profils publics visibles.

Les sections personnalisées de types connus sont également parcourues si elles sont visibles. Le HTML riche est converti en texte. Les sections et entrées marquées masquées sont ignorées.

## Données exclues par défaut

Le script utilise une liste blanche de champs et ne copie jamais l'objet Reactive Resume complet. L'adresse e-mail de l'en-tête est publiée sous forme de lien de contact, conformément au choix éditorial du profil. Les numéros de téléphone, la localisation exacte, la photo, les champs personnalisés personnels, références, intérêts, notes/metadata Reactive Resume, paramètres de mise en page et propriétés inconnues restent exclus. Les coordonnées reconnues présentes dans les descriptions textuelles sont également filtrées. Le numéro de téléphone n'est jamais repris dans le README public ; préfère un canal de contact contrôlé plutôt qu'une ligne téléphonique indexable publiquement.

Cette extraction ne peut pas identifier toute information personnelle rédigée librement. Relis donc le `profile.public.json` généré avant tout commit. Le fichier original ne doit jamais être ajouté au dépôt public.

## Où placer l'export ?

Nulle part dans le dépôt. Passe son chemin en argument au script. Le fichier peut rester dans ton dossier Documents ou Téléchargements, ou dans un stockage privé. GitHub Actions n'a besoin que de la projection publique générée.

## Catalogue CV indépendant

Les PDF ne sont pas générés par ce projet. Dépose uniquement les PDF déjà exportés et approuvés dans `assets/cv/`, puis ajoute leurs chemins et identifiants dans `cv/catalog.public.json`. Le catalogue construit un paragraphe avec placeholders `{{cv:id}}` et un tableau automatique de téléchargement. Voir `docs/CV_CATALOG.md`.
