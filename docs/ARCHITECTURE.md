# Architecture du profil GitHub

## Principes

- L'export JSON complet de Reactive Resume est l'unique source éditoriale du parcours.
- `profile.public.json` est une projection générée, filtrée et publiable. Il ne doit jamais être édité à la main.
- `cv/catalog.public.json` est le seul fichier du catalogue à maintenir manuellement. Il référence uniquement les PDF que l'on souhaite rendre accessibles.
- Les données GitHub sont collectées à la génération depuis les dépôts publics appartenant au compte.
- Le README et toutes les cartes SVG sont des sorties générées. Ne pas modifier `README.md` ou `assets/cards/*.svg` manuellement.
- L'export Reactive Resume original reste en dehors du dépôt public.

## Flux

```text
Export Reactive Resume JSON (local, privé)
                  |
                  v
scripts/import_reactive_resume.py
                  |
                  v
profile.public.json (projection filtrée)
                  |
                  +--------------------------+
                  |                          |
                  v                          v
       GitHub REST API             cv/catalog.public.json
       dépôts publics              paragraphe + PDFs déclarés
                  |                          |
                  +-------------+------------+
                                |
                                v
                     scripts/build_profile.py
                                |
                +---------------+----------------+
                |               |                |
                v               v                v
             README.md     assets/cards/*.svg  Tests
```

## Commandes

Importer le CV maître :

```bash
python3 scripts/import_reactive_resume.py ~/Documents/CV/reactive-resume-export.json
```

Vérifier l'extraction sans écrire :

```bash
python3 scripts/import_reactive_resume.py ~/Documents/CV/reactive-resume-export.json --check
```

Construire le README à partir des données publiques GitHub :

```bash
python3 scripts/build_profile.py
```

Tester le projet :

```bash
python3 -m unittest discover -s tests -v
```

Pour les builds locaux fréquents, définir un `GITHUB_TOKEN` personnel à courte durée de vie dans l'environnement du shell est facultatif mais permet d'éviter les limites anonymes de l'API. Ne jamais stocker ce token dans le dépôt, le JSON de profil ou le workflow.

## Sorties générées

- `README.md` : présentation finale.
- `assets/cards/terminal-{compact,medium,wide}-{dark,light}.svg` : terminal animé responsive.
- `assets/cards/stack-{compact,medium,wide}-{dark,light}.svg` : répartition des langages et technologies.
- `assets/cards/overview-{compact,medium,wide}-{dark,light}.svg` : statistiques publiques GitHub.

Les cartes utilisent uniquement des SVG locaux et des animations CSS. Le mode `prefers-reduced-motion` désactive les animations.

## Données GitHub et exactitude

Le build ne lit que les dépôts publics du compte. Les dépôts privés ne sont ni demandés ni affichés. Les forks et dépôts archivés sont exclus de la sélection de projets et des mesures de stack.

La part des langages est calculée à partir des octets de langage actuellement détectés par GitHub dans les dépôts publics non-forks ayant reçu un push pendant les 730 derniers jours. Cela décrit la composition actuelle des dépôts actifs sur cette fenêtre ; ce n'est pas un historique du nombre de lignes écrites dans chaque langage sur deux ans.

Les statistiques sont publiques : dépôts, étoiles, forks et abonnés. Aucune donnée privée de contributions ni aucun compteur `count_private` n'est utilisé.

## Publication

GitHub Actions exécute tests et génération. Le workflow ne reçoit que `profile.public.json`, le catalogue public et les PDF explicitement référencés. Il n'accède jamais à l'export Reactive Resume maître.
