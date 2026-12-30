# Catalogue des CV PDF

Le fichier `cv/catalog.public.json` est la source de vérité des documents PDF publiés. Le générateur ne fabrique, ne transforme et ne classe aucun CV. Il affiche uniquement les fichiers PDF que le catalogue référence et qui existent dans `assets/cv/`.

## Structure

```json
{
  "schema_version": 1,
  "intro_paragraph": "Pour découvrir mon parcours selon votre besoin, consultez {{cv:fullstack}}, {{cv:backend}} ou {{cv:mobile}}. Pour une vue complète, retrouvez {{cv:complete}}.",
  "documents": [
    {
      "id": "fullstack",
      "title": "CV Full-Stack",
      "link_label": "mon CV Full-Stack",
      "description": "Développement full-stack, conception logicielle et architecture.",
      "file": "assets/cv/dayane-assogba-fullstack.pdf",
      "order": 1
    },
    {
      "id": "backend",
      "title": "CV Backend",
      "link_label": "mon CV Backend",
      "description": "Backend, API, bases de données et infrastructure.",
      "file": "assets/cv/dayane-assogba-backend.pdf",
      "order": 2
    },
    {
      "id": "mobile",
      "title": "CV Mobile",
      "link_label": "mon CV Mobile",
      "description": "Applications mobiles et développement Flutter.",
      "file": "assets/cv/dayane-assogba-mobile.pdf",
      "order": 3
    },
    {
      "id": "complete",
      "title": "CV complet",
      "link_label": "mon CV complet",
      "description": "Vue intégrale du parcours professionnel et académique.",
      "file": "assets/cv/dayane-assogba-complete.pdf",
      "order": 4
    }
  ]
}
```

Les noms de PDF ci-dessus sont des exemples de convention ; ils ne sont pas créés par le générateur. Le catalogue livré dans le dépôt reste vide jusqu'à ce que les fichiers réels soient déposés et déclarés.

## Champs

- `schema_version` : version du format catalogue.
- `intro_paragraph` : une seule phrase ou un seul paragraphe compact. Le texte peut contenir autant de placeholders `{{cv:IDENTIFIANT}}` que nécessaire.
- `documents` : tableau sans limite artificielle de documents.
- `id` : identifiant stable en minuscules, chiffres, tirets et underscores. Il relie les placeholders aux documents ; il ne dépend pas de l'ordre.
- `title` : titre de la ligne dans le tableau.
- `link_label` : texte naturel injecté dans le paragraphe.
- `description` : courte explication de l'orientation du document.
- `file` : chemin relatif obligatoire sous `assets/cv/`, extension `.pdf`.
- `order` : ordre d'affichage dans le tableau. En cas d'égalité, le titre départage.

## Placeholders

`{{cv:fullstack}}` sera remplacé par un lien Markdown dont le texte provient de `link_label` et la cible de `file`. Un identifiant absent, dupliqué ou mal formé fait échouer la validation. Tous les fichiers déclarés doivent exister. Les chemins absolus, `..`, liens symboliques sortant du dossier et les fichiers hors de `assets/cv/` sont refusés.

Le tableau est généré automatiquement sous le paragraphe, avec le titre, la description et le lien de téléchargement. Ajouter un document consiste uniquement à déposer son PDF et à ajouter un objet dans `documents`, puis à insérer son placeholder dans le paragraphe si on souhaite le citer.

## Confidentialité

Ne déposer dans `assets/cv/` que des PDF déjà exportés, relus et approuvés pour diffusion publique. Le PDF complet peut contenir des coordonnées ou informations qui ne sont pas affichées dans `profile.public.json` : sa publication nécessite donc une validation distincte.
