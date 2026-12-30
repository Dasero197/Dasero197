# `profile.public.json` — schéma de sortie

Ce fichier est généré par `scripts/import_reactive_resume.py` à partir de l'export complet de Reactive Resume. Il ne doit pas être édité manuellement. Relancer l'import après chaque mise à jour du CV maître.

## Champs produits

| Champ | Origine Reactive Resume | Utilisation |
|---|---|---|
| `schema_version` | Générateur | Version de la projection publique. |
| `source` | Générateur | Indique qu'il s'agit d'une projection de Reactive Resume. |
| `stack_window_days` | Paramètre préservé | Fenêtre d'analyse des dépôts actifs, par défaut 730 jours. |
| `github_username` | Configuration existante ou valeur par défaut | Compte GitHub à analyser. |
| `display_name` | `basics.name` | Identité affichée. |
| `headline` | `basics.headline` | Titre professionnel dans le terminal. |
| `about` | `summary.content` si la section est visible | Présentation professionnelle. |
| `links` | `basics.website`, sections de profils visibles et liens historiques déjà publics | Réseaux et site web publics. |
| `experience` | `sections.experience` et sections personnalisées visibles | Expériences, rôles, périodes et descriptions. |
| `education` | `sections.education` visible | Formations. |
| `certifications` | `sections.certifications` visible | Certifications. |
| `skills` | `sections.skills` visible | Compétences et mots-clés. |
| `spoken_languages` | `sections.languages` visible | Langues et niveaux déclarés. |
| `resume_projects` | `sections.projects` visible | Descriptions de projets pouvant enrichir les dépôts GitHub correspondants. |
| `awards` / `publications` | Sections correspondantes visibles | Distinctions et publications, conservées pour des extensions de rendu. |
| `projects` | Configuration existante du profil | Ordre vedette, exclusions et découverte automatique. |

## Règles de confidentialité

Le script fonctionne en liste blanche : il copie uniquement les champs explicitement sélectionnés. Il ignore le reste de l'export.

Sont exclus par défaut :

- adresse e-mail et numéros de téléphone ;
- localisation exacte et photo ;
- champs personnalisés personnels ;
- références, intérêts et notes internes ;
- metadata Reactive Resume et préférences de mise en page ;
- sections ou entrées marquées `hidden: true` ;
- toutes les propriétés non reconnues.

Le HTML riche est converti en texte. Les adresses e-mail et chaînes ressemblant à des numéros de téléphone présentes dans les descriptions sont filtrées. Cela réduit les risques, mais ne peut pas détecter toutes les informations personnelles écrites en prose : relire `profile.public.json` avant publication.

## Ne pas modifier à la main

Ne pas y ajouter de données absentes du CV maître. Pour corriger une expérience, une formation, une certification ou une compétence, modifier le document Reactive Resume puis réimporter. Les règles de sélection GitHub déjà présentes dans `projects` sont préservées par l'import.
