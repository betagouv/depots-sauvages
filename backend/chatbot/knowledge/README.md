# Base de connaissances RAG du Chatbot

Ce répertoire contient le corpus documentaire indexé au démarrage par [`KnowledgeRetriever`](../retriever.py) pour alimenter les réponses juridiques et procédurales de l'Assistant IA (RAG léger de type BM25).

## Pourquoi ces fichiers sont versionnés dans Git ?

Les fichiers Markdown (`faq/`, `blog/`, `modeles/`, `custom/`) sont volontairement conservés dans le dépôt Git afin de garantir :
- un comportement RAG **déterministe, auditable et reproductible** entre les environnements (local, CI, staging, production) ;
- un démarrage rapide sans dépendance au parsing ODT ni à la base de production au runtime ;
- une maîtrise éditoriale stricte du contenu juridique injecté dans les prompts.

## Structure du répertoire

- **`faq/*.md`** : fiches FAQ extraites du dump de production (`<!-- slug: ... -->` conservé pour générer des liens internes `/faq/<slug>`).
  - Note : `vous_n_êtes_pas_une_collectivité.md` est ignoré par le retriever côté agents (réservé aux particuliers).
- **`blog/*.md`** : articles de blog issus du dump de production (liens `/blog/<slug>`).
- **`modeles/*.md`** : texte extrait des modèles ODT officiels (`backend/doc_maker/doc_templates/*.odt`).
- **`custom/*.md`** : guides métier rédigés manuellement pour couvrir les cas terrain sensibles (calcul des amendes, qualification, suivi de procédure). Ces fichiers ne sont **pas** écrasés par le script de génération.
- **`raw/prod_dump_faq_blog.json`** : export JSON brut Wagtail/Django des FAQ et articles de blog utilisé comme source de régénération (ignoré par `KnowledgeRetriever`).

> Les fichiers `README.md` sont systématiquement ignorés par `KnowledgeRetriever`.

## Régénérer la base de connaissances

Après une mise à jour des modèles ODT (`backend/doc_maker/doc_templates/*.odt`) ou du dump brut (`backend/chatbot/knowledge/raw/prod_dump_faq_blog.json`), exécuter :

```bash
pipenv run python scripts/build_chatbot_knowledge.py
```

Le script :
1. Extrait le contenu XML des fichiers `.odt` vers `backend/chatbot/knowledge/modeles/*.md`.
2. Convertit les blocs HTML/TipTap des FAQ et articles du dump JSON en Markdown dans `faq/` et `blog/` (avec balise `<!-- slug: ... -->` pour les FAQ).
3. Préserve les guides manuels dans `custom/` et crée `custom/README.md` s'il est absent.

Vérifier ensuite le diff Git et exécuter les tests RAG (`pipenv run pytest backend/chatbot/tests.py`) avant de committer.
