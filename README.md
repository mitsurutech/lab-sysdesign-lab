# System design lab with Docker Compose: a load balancer, a cache and a queue, measured under load

[English](README.md) | [Français](README.fr.md) | [Español](README.es.md) | [日本語](README.ja.md) | [Deutsch](README.de.md)

[![check](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml/badge.svg)](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml)

A ready-made lab for classrooms, from the [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning), where schools, colleges and universities give every student their own databases, containers and terminal in the browser. It teaches system design by measuring it: a small shop's back end with nginx as a load balancer in front of two copies of a web service, a database made slow on purpose, a Valkey cache and a queue with a worker, and a load generator that prints requests a second, p50, p95 and p99 latency and errors. Students add a second copy, stop one, switch on the cache and move slow work to a queue, and see what each change does to the numbers.

It is one `docker-compose` file, `compose.yaml`, and it runs the same on your own machine as it does on the platform, where every student gets a private copy with no way out to the internet. Nothing is downloaded at start beyond the three pinned images.

## What is in it

Six services from three official images (`nginx:1.27.5-alpine`, `python:3.12.15-alpine`, `valkey/valkey:8.1.10-alpine`), 352 MB of memory in all. The entrypoints write every file from fixed text, with Python's standard library alone; `src/` holds the same files to read, and `test/check.sh` checks they match.

- `lb`, nginx, sharing requests between `app1` and `app2` in turn (round robin). It looks each copy's name up again every two seconds, so a started copy comes back even on a new address. A stopped copy is not taken out: nginx keeps its last address and tries it again every few seconds, and each try waits a second before the request goes to the other copy.
- `app1` and `app2`, two copies of `app.py`. A copy answers one request at a time, spends 20 ms on each, and says which copy answered.
- `db`, `db.py`, a database of 20 items where every read waits 100 ms.
- `cache`, Valkey, used for cache-aside reads with a time to live (TTL) and as the queue.
- `worker`, which sends each order's receipt from the queue (500 ms each) and holds `load.py`, the load generator, and `ctl.py`, the switches for the cache, the TTL and the queue.

## What it shows

Measured on one machine; your numbers will move a little from run to run.

```bash
docker exec worker python3 load.py --to http://app1:8000
```

One copy: 80 requests, 4 at a time, about 8 a second with a p50 of about 500 ms, because each request waits for the ones in front of it.

```bash
docker exec worker python3 load.py
```

Two copies behind `lb`: `answered by: app1 40, app2 40`, about 16 a second, p50 about 250 ms. After `docker stop app2` and a few seconds, the same run is answered by `app1` alone with `errors: 0`, though a few requests wait about a second while nginx still tries the stopped copy, so the p99 passes a second. With `python3 ctl.py cache on`, database reads fall from 80 to 20 and then to 0, and a price changed in the database still reads the old price from the cache until the TTL runs out. With `python3 ctl.py queue on`, orders that took about 1,050 ms answer in about 45 ms, and `docker logs worker` shows the receipts going out.

## Using it on the platform

The platform gives every student their own copy of a lab, in the browser, with a terminal beside it. The terminal has `curl`, so `curl http://lb/item/3` asks for an item at once, and `docker exec worker python3 load.py` runs the load generator.

**To try it:** open the [container page](https://mitsurutech.co.uk/container), find this lab in **Sample labs** and press Start. It needs a free account.

**To set it as work for a class:**

1. In your module, make a task of type **Lab** and choose **In a GitHub repository**.
2. Give `https://github.com/mitsurutech/lab-sysdesign-lab` with the branch `main`. The compose file is the default, `compose.yaml`. Fork the repository first if you want to change it, for example to make the database slower.
3. Publish. Every student's copy starts from the commit you published, so a later change here does not alter a lab already set.

The help manual's [page for the system design lab](https://mitsurutech.co.uk/help/lab-sysdesign-lab) and its [guide to container labs](https://mitsurutech.co.uk/help/labs) cover the rest. The matching basic lesson is [System Design Basics](https://mitsurutech.co.uk/resources/basics/system-design-basics), open to read without an account. No college account yet? [Your first year is free](https://mitsurutech.co.uk/pricing) for up to 50 students, and [signing up](https://mitsurutech.co.uk/signup) takes an email address.

## Running it on your own machine

You need Docker with the Compose plugin.

```bash
docker compose -f compose.yaml -f local.yaml up
```

Then in a second terminal `docker compose exec worker python3 load.py` runs the load generator, and `curl http://127.0.0.1:8080/item/3` asks the load balancer for an item. `local.yaml` publishes the load balancer's port on `127.0.0.1` only, so it is reachable from your own computer and from nowhere else. Stop it with `Ctrl-C`, and remove it with `docker compose -f compose.yaml -f local.yaml down -v`.

## What does not work in a lab

The lab has no way out to the internet, so nothing can be installed or downloaded into it. **Nothing is saved**: stopping the lab forgets every file, so a student copies their work out before they stop it. The database and the receipts are slow on purpose, by fixed waits, so the numbers show the shape of each change rather than how fast a real shop would be. The comment at the top of `compose.yaml` says what the lab is and what to hand in.

## Checking the lab

`test/check.sh` starts the lab the way the platform's runner starts every service (all capabilities dropped, `no-new-privileges`, a process limit, memory limits, and no way out to the internet) and then checks that the lab does what its compose file says: which copy answered, the errors, the database reads and the prices exactly, and the timings by their shape. It needs Docker and runs on every push, which is the badge at the top.

```bash
test/check.sh
```

## Licence

This work is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). You may share it and adapt it for learning and teaching, if you credit Mitsuru Technologies Ltd, do not use it commercially, and share anything you make from it under the same licence. The full text is in the `LICENSE` file.

## About

Made by [Mitsuru Technologies](https://mitsurutech.co.uk) for the [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning): Python, Java, Go, Node, SQL and Linux in the browser for schools and colleges, with container labs, web apps deployed from GitHub, and quizzes that mark themselves. Try code with no account in the [playground](https://mitsurutech.co.uk/playground).

More labs from the same place: [lab-valkey](https://github.com/mitsurutech/lab-valkey), [lab-kafka](https://github.com/mitsurutech/lab-kafka), [lab-harden-nginx](https://github.com/mitsurutech/lab-harden-nginx), [lab-observability](https://github.com/mitsurutech/lab-observability).
