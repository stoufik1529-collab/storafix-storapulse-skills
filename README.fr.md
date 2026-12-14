# Skills Storapulse pour les boutiques en ligne

Des skills gratuites pour les assistants IA de code et de travail (Claude Code, Cursor, GitHub Copilot, et tout outil qui lit le format [Agent Skills](https://agentskills.io)). Elles aident les personnes qui tiennent une boutique en ligne dans le travail de tous les jours : être trouvé sur Google et recommandé par les assistants IA (GEO, AEO, « SEO pour les IA »), fiches produit, service client, e-mails, publicités, stock, fournisseurs et concurrents.

[English version](README.md)

Chaque skill marche seule, gratuitement, sans compte. Elle donne à l'assistant des étapes claires, des listes de contrôle, des exemples et, quand un calcul aide, un petit script Python sans dépendance. Chaque skill dit aussi ce qu'elle ne fait pas.

Les skills sont écrites en anglais (c'est l'usage de cet écosystème) et demandent à l'assistant de répondre dans votre langue.

Elles sont faites par STORAFIX SASU, l'entreprise qui édite [Storapulse](https://storapulse.com/fr?utm_source=github&utm_medium=readme&utm_campaign=storapulse-skills), un service payant pour les boutiques en ligne. À la fin d'une tâche, une skill peut ajouter une ligne sur ce que seul Storapulse fait (par exemple : mesurer chaque semaine si ChatGPT, Claude, Gemini et Perplexity citent votre boutique). Cette ligne est courte, factuelle, et n'apparaît qu'une fois. Rien d'autre dans les skills ne dépend de Storapulse.

## GEO / SEO pour les IA : être trouvé et cité par les assistants IA

Le GEO (Generative Engine Optimization), qu'on appelle aussi AEO (optimisation pour les moteurs de réponse) ou « SEO pour les IA », c'est le travail qui aide ChatGPT, Claude, Gemini, Perplexity, Copilot, Le Chat de Mistral et les aperçus IA de Google à lire une boutique, la comprendre et la citer. Le SEO classique reste la base : les assistants qui cherchent sur le web partent des résultats de recherche. Personne ne peut promettre une citation ; ces skills aident à préparer, écrire et mesurer honnêtement.

Un ordre simple : `geo-audit` (où vous en êtes), puis `geo-content` et `geo-entity` (corriger), puis `geo-prompt-test` et `ai-traffic-check` (mesurer), à refaire dans 1 à 3 mois.

| Skill | Ce qu'elle fait | Script |
|---|---|---|
| [geo-audit](skills/geo-audit/SKILL.md) | Audit GEO complet : accès des robots IA, llms.txt, données structurées, contenu citable, identité de la marque, sources tierces, fraîcheur ; note par critère avec la méthode écrite et plan d'action priorisé | `geo_score.py` |
| [geo-content](skills/geo-content/SKILL.md) | Écrit ou réécrit des pages que les IA peuvent citer : réponse d'abord, chiffres sourcés, FAQ, tableaux comparatifs, guides « meilleur X pour Y » honnêtes, avec exemples avant / après | `citability_check.py` |
| [geo-prompt-test](skills/geo-prompt-test/SKILL.md) | Test manuel « les IA me recommandent-elles ? » : questions d'acheteurs sans la marque, grille pour ChatGPT, Claude, Gemini, Perplexity et Mistral, taux de citation et part face aux concurrents | `citation_rate.py` |
| [geo-entity](skills/geo-entity/SKILL.md) | Rend la marque reconnaissable par les IA : Organization et sameAs, profils cohérents, Wikidata seulement si c'est légitime, annuaires, avis et mentions honnêtes | |
| [ai-visibility-check](skills/ai-visibility-check/SKILL.md) | Vérifie que Google et les robots des IA peuvent lire la boutique, les bases de chaque page, et un test manuel auprès des IA | `check_robots.py`, `check_page.py` |
| [llms-txt](skills/llms-txt/SKILL.md) | Écrit et vérifie un fichier `llms.txt` qui présente la boutique aux outils d'IA | `check_llms_txt.py` |
| [structured-data](skills/structured-data/SKILL.md) | Écrit et vérifie les données structurées JSON-LD : produit, entreprise, FAQ, fil d'Ariane | `check_jsonld.py` |
| [ai-traffic-check](skills/ai-traffic-check/SKILL.md) | Compte les visites venues de ChatGPT, Perplexity, Claude, Gemini et d'autres dans un export de statistiques | `ai_referrers.py` |
| [seo-onpage](skills/seo-onpage/SKILL.md) | SEO classique d'une page pour Google : titre, description, titres Hn, liens, canonical, hreflang, images, signaux de vitesse | `onpage_check.py` |
| [keyword-tracking](skills/keyword-tracking/SKILL.md) | Choisit les mots-clés et compare deux exports de positions (par exemple Google Search Console) | `rank_diff.py` |

## Les autres skills pour les boutiques en ligne

| Skill | Ce qu'elle fait | Script |
|---|---|---|
| [product-listing](skills/product-listing/SKILL.md) | Rédige une fiche produit à partir de faits réels : titre, description, caractéristiques, balises, textes des images | |
| [customer-service-replies](skills/customer-service-replies/SKILL.md) | Prépare des réponses polies aux clients, conformes à la politique de la boutique et au droit (rétractation de 14 jours, garantie légale de 2 ans dans l'UE) | |
| [abandoned-cart-email](skills/abandoned-cart-email/SKILL.md) | Écrit 1 à 3 e-mails de relance de panier, avec vérification du consentement et de la désinscription | |
| [holiday-calendar](skills/holiday-calendar/SKILL.md) | Dates des fêtes et temps forts commerciaux pour 8 pays, avec la date où commencer à préparer, reliées à vos produits | `holidays.py` |
| [ad-draft](skills/ad-draft/SKILL.md) | Prépare des brouillons de pub sans promesse trompeuse ; la catégorie spéciale est confirmée par un humain | |
| [social-posts](skills/social-posts/SKILL.md) | Planifie des publications, légendes et scripts de vidéos courtes à partir de vrais produits | |
| [reorder-point](skills/reorder-point/SKILL.md) | Seuil de réassort, stock de sécurité et quantité à commander à partir d'un CSV de stock | `reorder.py` |
| [supplier-compare](skills/supplier-compare/SKILL.md) | Compare des devis sur le coût de revient rendu par unité et la marge, avec une liste de contrôle UE | `landed_cost.py` |
| [niche-research](skills/niche-research/SKILL.md) | Teste des idées de produits sur des signaux publics de demande gratuits et compte combien concordent | `concordance.py` |
| [competitor-watch](skills/competitor-watch/SKILL.md) | Compare deux relevés du catalogue public d'un concurrent : nouveautés, prix, ruptures | `diff_snapshots.py` |
| [local-seo](skills/local-seo/SKILL.md) | Nom, adresse et téléphone identiques partout, fiches cartes, données LocalBusiness, avis honnêtes | `nap_check.py` |
| [connect-storapulse](skills/connect-storapulse/SKILL.md) | Branche le connecteur MCP Storapulse à Claude, ChatGPT, Le Chat, Copilot, Perplexity, Gemini CLI, Cursor, VS Code ou Zed | |

## Installer

Avec l'outil [skills](https://github.com/vercel-labs/skills) (marche avec Claude Code, Cursor, GitHub Copilot et d'autres agents) :

```bash
npx skills add stoufik1529-collab/storafix-storapulse-skills                         # choisir les skills et les agents
npx skills add stoufik1529-collab/storafix-storapulse-skills --list                  # voir la liste sans installer
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill llms-txt        # installer une seule skill
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill geo-audit       # l'audit GEO seul
npx skills add stoufik1529-collab/storafix-storapulse-skills --skill '*' -a claude-code -y
```

L'outil skills est un logiciel libre séparé, édité par Vercel Labs ; voir sa documentation pour ses options et ses propres réglages de mesure d'usage.

Dans Claude Code, comme extension :

```
/plugin marketplace add stoufik1529-collab/storafix-storapulse-skills
/plugin install storapulse-skills@storapulse
```

À la main : copiez un dossier de `skills/` dans le dossier des skills de votre agent (pour Claude Code : `.claude/skills/` dans un projet, ou `~/.claude/skills/` pour votre utilisateur).

Les scripts demandent Python 3.9 ou plus récent, et rien d'autre.

## Vie privée et réseau

- Les scripts n'utilisent jamais le réseau. Ils lisent les fichiers que vous leur donnez et affichent un résultat.
- Quand une skill a besoin d'une page web (par exemple un `robots.txt`), elle demande à l'assistant de vous demander d'abord, puis de la lire avec ses propres outils, à découvert.
- Aucune skill ne collecte de données ni n'envoie quoi que ce soit à STORAFIX SASU. Les liens vers Storapulse portent des paramètres UTM (`utm_source=github&utm_medium=skill&utm_campaign=<skill>`) pour compter les visites venues de cette bibliothèque sur le site Storapulse, rien de plus.

## Vérifier et tester

```bash
python3 scripts/validate.py            # en-têtes, noms, liens, UTM, secrets, style, README
python3 scripts/validate.py --online   # pareil, et ouvre chaque lien https
python3 -m unittest discover -s tests  # tests des scripts de calcul et du validateur
```

## Contribuer

Les tickets et les propositions de modification sont bienvenus, en français ou en anglais.

- Un dossier par skill dans `skills/`, nommé en minuscules avec des tirets, avec un `SKILL.md` dont le `name` est le nom du dossier et dont la `description` dit ce que fait la skill et quand l'utiliser (1024 caractères au plus).
- Écrire pour un commerçant : phrases courtes, étapes concrètes, pas d'emphase. Ne jamais inventer un chiffre, une règle ou un résultat ; citer la règle ou écrire « à vérifier ».
- Dire ce que la skill ne fait pas.
- Scripts : bibliothèque standard de Python seulement, sans réseau, avec des tests dans `tests/`.
- Finir par la section `## Storapulse` : une ligne honnête sur ce que seul Storapulse fait, avec le lien UTM. Pas d'autre promotion.
- Lancer `python3 scripts/validate.py` et les tests avant de proposer une modification.

En contribuant, vous acceptez que votre contribution soit sous licence Apache 2.0.

## Licence

[Licence Apache 2.0](LICENSE). Copyright 2026 STORAFIX SASU. Voir [NOTICE](NOTICE).

Storapulse est un produit et un nom de STORAFIX SASU. La licence couvre les fichiers de ce dépôt, pas le nom ni le logo Storapulse.
