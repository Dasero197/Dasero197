# Sélection et classement des projets

Les dépôts sélectionnés proviennent exclusivement de l'API des dépôts publics appartenant au compte GitHub configuré dans `profile.public.json`.

## Ordre de sélection

1. Les dépôts dans `projects.featured` sont affichés en premier, dans l'ordre déclaré.
2. `projects.excluded` retire explicitement les dépôts de la présentation.
3. La découverte automatique complète la liste avec les dépôts non-forks et non-archivés les plus récemment poussés.
4. Le nombre maximum est piloté par `projects.max_projects`, avec une limite technique de sécurité de 30.
5. Les dépôts sans description GitHub et sans description correspondante dans les projets visibles du CV ne sont pas affichés. Aucun texte générique n'est inventé.

## Catégories

Le classement s'appuie sur le nom, la description, les topics et le langage principal du dépôt. Catégories actuelles :

- Systems & developer tools
- AI & data
- Backend & infrastructure
- Applications & products
- Other projects

Les descriptions de la section Projects de Reactive Resume peuvent enrichir un dépôt si son URL pointe vers son URL GitHub. Le CV n'est pas utilisé pour fabriquer des statistiques GitHub.

## Forks, archives et dépôts privés

- Les dépôts privés ne sont jamais demandés ni affichés.
- Les forks et dépôts archivés sont exclus de la sélection.
- Le dépôt du README de profil est exclu.
- Les étoiles et forks affichés sont ceux du dépôt public au moment du build.

Les règles `featured`, `excluded`, `auto_discovery`, `max_projects`, `exclude_forks` et `exclude_archived` sont préservées à l'import du CV afin de garder les choix éditoriaux existants.
