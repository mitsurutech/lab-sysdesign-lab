# Laboratoire de conception de systèmes avec Docker Compose : répartiteur de charge, cache et file d'attente, mesurés sous charge

[English](README.md) | [Français](README.fr.md) | [Español](README.es.md) | [日本語](README.ja.md) | [Deutsch](README.de.md)

[![check](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml/badge.svg)](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml)

Un laboratoire prêt pour la classe, issu de la [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning), où les écoles, les lycées et les universités donnent à chaque étudiant ses propres bases de données, conteneurs et terminal dans le navigateur. Il fait apprendre la conception de systèmes en la mesurant : le back-end d'une petite boutique, avec nginx comme répartiteur de charge devant deux copies d'un service web, une base de données ralentie exprès, un cache Valkey et une file d'attente avec un worker, et un générateur de charge qui affiche les requêtes par seconde, la latence p50, p95 et p99 et les erreurs. Les étudiants ajoutent une deuxième copie, en arrêtent une, activent le cache et déplacent un travail lent dans une file, et voient ce que chaque changement fait aux chiffres.

C'est un seul fichier `docker-compose`, `compose.yaml`, qui fonctionne de la même façon sur votre machine et sur la plateforme, où chaque étudiant reçoit une copie privée sans accès à internet. Rien n'est téléchargé au démarrage en dehors des trois images épinglées.

## Ce qu'il contient

Six services issus de trois images officielles (`nginx:1.27.5-alpine`, `python:3.12.15-alpine`, `valkey/valkey:8.1.10-alpine`), 352 Mo de mémoire en tout. Les points d'entrée écrivent chaque fichier à partir d'un texte fixe, avec la seule bibliothèque standard de Python ; `src/` contient les mêmes fichiers à lire, et `test/check.sh` vérifie qu'ils sont identiques.

- `lb`, nginx, qui envoie les requêtes à `app1` et `app2` à tour de rôle (round robin). Il cherche de nouveau le nom de chaque copie toutes les deux secondes : une copie redémarrée revient, même avec une nouvelle adresse. Une copie arrêtée ne sort pas de la rotation : nginx garde sa dernière adresse et l'essaie de nouveau toutes les quelques secondes, et chaque essai attend une seconde avant que la requête parte vers l'autre copie.
- `app1` et `app2`, deux copies de `app.py`. Une copie répond à une requête à la fois, y passe 20 ms et dit quelle copie a répondu.
- `db`, `db.py`, une base de 20 articles où chaque lecture attend 100 ms.
- `cache`, Valkey, utilisé pour les lectures cache-aside avec une durée de vie (TTL) et comme file d'attente.
- `worker`, qui envoie le reçu de chaque commande depuis la file (500 ms chacun) et contient `load.py`, le générateur de charge, et `ctl.py`, les interrupteurs du cache, du TTL et de la file.

## Ce qu'il montre

Mesuré sur une machine ; vos chiffres varieront un peu d'une fois à l'autre.

```bash
docker exec worker python3 load.py --to http://app1:8000
```

Une copie : 80 requêtes, 4 à la fois, environ 8 par seconde avec un p50 d'environ 500 ms, car chaque requête attend celles qui sont devant elle.

```bash
docker exec worker python3 load.py
```

Deux copies derrière `lb` : `answered by: app1 40, app2 40`, environ 16 par seconde, p50 d'environ 250 ms. Après `docker stop app2` et quelques secondes, la même mesure est servie par `app1` seule, avec `errors: 0`, même si quelques requêtes attendent environ une seconde pendant que nginx essaie encore la copie arrêtée : le p99 dépasse alors une seconde. Avec `python3 ctl.py cache on`, les lectures dans la base passent de 80 à 20 puis à 0, et un prix modifié dans la base reste l'ancien dans le cache jusqu'à la fin du TTL. Avec `python3 ctl.py queue on`, des commandes qui prenaient environ 1 050 ms répondent en environ 45 ms, et `docker logs worker` montre les reçus qui partent.

## Sur la plateforme

La plateforme donne à chaque étudiant sa propre copie du laboratoire, dans le navigateur, avec un terminal à côté. Le terminal dispose de `curl`, donc `curl http://lb/item/3` demande tout de suite un article, et `docker exec worker python3 load.py` lance le générateur de charge.

**Pour l'essayer :** ouvrez la [page des conteneurs](https://mitsurutech.co.uk/container), trouvez ce laboratoire dans **Sample labs** et appuyez sur Start. Un compte gratuit suffit.

**Pour le donner à une classe :**

1. Dans votre module, créez une tâche de type **Lab** et choisissez **In a GitHub repository**.
2. Indiquez `https://github.com/mitsurutech/lab-sysdesign-lab` avec la branche `main`. Le fichier compose est celui par défaut, `compose.yaml`. Faites d'abord un fork du dépôt si vous voulez le modifier, par exemple pour rendre la base plus lente.
3. Publiez. Chaque copie part du commit publié, si bien qu'un changement ultérieur ici ne modifie pas un laboratoire déjà donné.

La [page du manuel sur le laboratoire de conception de systèmes](https://mitsurutech.co.uk/fr/help/lab-sysdesign-lab) et son [guide des laboratoires en conteneur](https://mitsurutech.co.uk/fr/help/labs) couvrent le reste. La leçon de base associée est [System Design Basics](https://mitsurutech.co.uk/fr/resources/basics/system-design-basics), lisible sans compte. Pas encore de compte d'établissement ? [La première année est gratuite](https://mitsurutech.co.uk/fr/pricing) jusqu'à 50 étudiants, et [l'inscription](https://mitsurutech.co.uk/signup) ne demande qu'une adresse e-mail.

## Sur votre propre machine

Il vous faut Docker avec le plugin Compose.

```bash
docker compose -f compose.yaml -f local.yaml up
```

Puis, dans un second terminal, `docker compose exec worker python3 load.py` lance le générateur de charge, et `curl http://127.0.0.1:8080/item/3` demande un article au répartiteur. `local.yaml` publie le port du répartiteur sur `127.0.0.1` seulement, donc il n'est joignable que depuis votre ordinateur. Arrêtez avec `Ctrl-C`, et supprimez avec `docker compose -f compose.yaml -f local.yaml down -v`.

## Ce qui ne marche pas dans un laboratoire

Le laboratoire n'a aucun accès à internet : rien ne peut y être installé ni téléchargé. **Rien n'est enregistré** : arrêter le laboratoire efface chaque fichier, donc l'étudiant copie son travail avant de l'arrêter. La base et les reçus sont lents exprès, par des attentes fixes : les chiffres montrent l'effet de chaque changement, pas la vitesse d'une vraie boutique. Le commentaire en tête de `compose.yaml` dit ce qu'est le laboratoire et ce qu'il faut rendre.

## Vérifier le laboratoire

`test/check.sh` démarre le laboratoire comme le fait l'exécuteur de la plateforme pour chaque service (toutes les capacités retirées, `no-new-privileges`, une limite de processus, des limites de mémoire et aucun accès à internet), puis vérifie ce qu'affiche chaque commande : la copie qui a répondu, les erreurs, les lectures dans la base et les prix exactement, et les temps par leur allure. Il lui faut Docker, et il tourne à chaque push : c'est le badge en haut.

```bash
test/check.sh
```

## Licence

Ce travail est sous licence [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.fr). Vous pouvez le partager et l'adapter pour apprendre et enseigner, en citant Mitsuru Technologies Ltd, sans usage commercial, et en partageant ce que vous en tirez sous la même licence. Le texte complet est dans le fichier `LICENSE`.

## À propos

Réalisé par [Mitsuru Technologies](https://mitsurutech.co.uk) pour la [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning) : Python, Java, Go, Node, SQL et Linux dans le navigateur pour les écoles et les établissements, avec des laboratoires en conteneur, des applications web déployées depuis GitHub et des quiz qui se corrigent seuls. Essayez du code sans compte dans le [bac à sable](https://mitsurutech.co.uk/playground).

Autres laboratoires : [lab-valkey](https://github.com/mitsurutech/lab-valkey), [lab-kafka](https://github.com/mitsurutech/lab-kafka), [lab-harden-nginx](https://github.com/mitsurutech/lab-harden-nginx), [lab-observability](https://github.com/mitsurutech/lab-observability).
