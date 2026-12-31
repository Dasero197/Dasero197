# Design system du profil

## Direction visuelle

Le profil reprend la logique terminal sobre de la référence Saatvik sans reproduire ses illustrations ou son identité. Le langage visuel repose sur une fenêtre shell, une typographie monospace, des filets fins, peu de couleurs et une hiérarchie lisible.

## Cartes SVG

- `terminal` : transcript animé mêlant commandes usuelles (`whoami`, `git -C … log -1 --oneline`) et pseudo-commandes de présentation (`focus --current`, `uptime --public`). Le dépôt affiché est choisi à chaque génération depuis l’activité publique GitHub la plus récente, en excluant le dépôt du profil lui-même ; son dernier commit est repris sans texte ni SHA inventés. L’identité et le focus viennent du CV, les métriques de GitHub. Les commandes sont cyan, l’identité claire, le focus vert et le dernier commit violet/ambre. Le SVG est une illustration pré-rendue, pas un shell interactif ; les résultats utilisent une taille supérieure aux prompts.
- `stack` : barre segmentée proportionnelle aux octets actuels de langages dans les dépôts publics actifs, puis légende et technologies issues du CV.
- `overview` : dépôts publics, étoiles, forks et abonnés.

Chaque carte est rendue en trois largeurs (380, 600 et 840 unités) et deux thèmes (dark/light). Le README choisit la ressource avec `<picture>` et `prefers-color-scheme`.

## Animation et accessibilité

Les cartes utilisent des animations CSS keyframes intégrées aux SVG, car le proxy d'images GitHub peut neutraliser les scripts. Les animations sont limitées à l'écriture progressive, l'apparition de lignes, le remplissage de la barre et l'apparition des métriques. `prefers-reduced-motion: reduce` désactive les animations.

## README

Le README suit une hiérarchie éditoriale courte et régulière : terminal, profil, stack, projets, activité récente, parcours, formation, certifications, langues, compétences détaillées, CV et statistiques publiques. Des séparateurs discrets structurent les grandes zones sans ajouter de badges décoratifs.

- Les descriptions de projets qui contiennent des puces issues du CV sont converties en sous-listes Markdown pour éviter les paragraphes compacts.
- Les quatre expériences les plus récentes restent visibles. Les responsabilités détaillées et les expériences antérieures sont repliées dans des blocs `<details>` afin de garder une première lecture rapide sans supprimer le contenu.
- La table de compétences utilise les colonnes « Domaine » et « Technologies, méthodes et pratiques ». Le champ `proficiency` est interprété comme un inventaire technique lorsqu'il contient une liste séparée par des virgules, comme dans l'export actuel.
- La liste de technologies n'affiche plus les intitulés de catégories comme s'il s'agissait d'outils. La carte Stack présente une sélection compacte de technologies réellement extraites des compétences et des dépôts.
- Les dates d'activité sont localisées en français.
- Le catalogue CV conserve son paragraphe à placeholders et son tableau généré à partir des mêmes documents.

Aucune carte supplémentaire n'est ajoutée à ce stade : terminal, stack et aperçu GitHub couvrent déjà les trois informations visuelles les plus utiles. Les projets, expériences et compétences sont plus lisibles en texte structuré qu'en cartes graphiques supplémentaires.

## Éléments hérités de l'ancien README

- La présentation personnelle est reprise depuis le résumé Reactive Resume ; la singularité du parcours en imagerie médicale reste présente si elle apparaît dans les sections visibles du CV.
- Le lien GitHub vers le dépôt courant et Instagram ne sont pas répétés. L'e-mail d'en-tête est rendu comme ancre HTML `mailto:` dont le libellé visible reste « E-mail » ; le numéro de téléphone reste exclu du profil public.
- La grande collection de badges de technologies est remplacée par la carte mesurée de langages et une liste plus courte de compétences déclarées dans le CV.
- Les statistiques GitHub existantes sont remplacées par une carte locale de métriques publiques, sans compteur de dépôts privés.
- Le visitor counter est conservé discrètement.
- Le principe de « top contributed repo » devient une activité récente basée sur les derniers commits publics des dépôts propres.
- Les trophées décoratifs et la citation aléatoire sont retirés, car ils n'expliquent ni le travail ni les compétences.
