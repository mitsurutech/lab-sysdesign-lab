# Laboratorio de diseño de sistemas con Docker Compose: balanceador de carga, caché y cola, medidos bajo carga

[English](README.md) | [Français](README.fr.md) | [Español](README.es.md) | [日本語](README.ja.md) | [Deutsch](README.de.md)

[![check](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml/badge.svg)](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml)

Un laboratorio listo para clase, de la [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning), donde institutos, centros y universidades dan a cada estudiante sus propias bases de datos, contenedores y terminal en el navegador. Enseña diseño de sistemas midiéndolo: el back-end de una pequeña tienda, con nginx como balanceador de carga delante de dos copias de un servicio web, una base de datos lenta a propósito, una caché Valkey y una cola con un worker, y un generador de carga que muestra peticiones por segundo, latencia p50, p95 y p99 y errores. Los estudiantes añaden una segunda copia, paran una, activan la caché y pasan un trabajo lento a una cola, y ven qué hace cada cambio con los números.

Es un solo archivo `docker-compose`, `compose.yaml`, y funciona igual en tu ordenador que en la plataforma, donde cada estudiante recibe una copia privada sin salida a internet. Al arrancar no se descarga nada aparte de las tres imágenes fijadas.

## Qué contiene

Seis servicios de tres imágenes oficiales (`nginx:1.27.5-alpine`, `python:3.12.15-alpine`, `valkey/valkey:8.1.10-alpine`), 352 MB de memoria en total. Los puntos de entrada escriben cada archivo a partir de un texto fijo, solo con la biblioteca estándar de Python; `src/` guarda los mismos archivos para leerlos, y `test/check.sh` comprueba que coinciden.

- `lb`, nginx, que reparte las peticiones entre `app1` y `app2` por turnos (round robin). Vuelve a buscar el nombre de cada copia cada dos segundos, así que una copia que arranca vuelve aunque tenga otra dirección. Una copia parada no sale del reparto: nginx guarda su última dirección y la vuelve a probar cada pocos segundos, y cada intento espera un segundo antes de que la petición vaya a la otra copia.
- `app1` y `app2`, dos copias de `app.py`. Una copia atiende una petición cada vez, tarda 20 ms en cada una y dice qué copia respondió.
- `db`, `db.py`, una base de datos de 20 artículos donde cada lectura espera 100 ms.
- `cache`, Valkey, usada para lecturas cache-aside con un tiempo de vida (TTL) y como cola.
- `worker`, que envía el recibo de cada pedido desde la cola (500 ms cada uno) y contiene `load.py`, el generador de carga, y `ctl.py`, los interruptores de la caché, el TTL y la cola.

## Qué muestra

Medido en una máquina; tus números cambiarán un poco de una vez a otra.

```bash
docker exec worker python3 load.py --to http://app1:8000
```

Una copia: 80 peticiones, de 4 en 4, unas 8 por segundo con un p50 de unos 500 ms, porque cada petición espera a las que tiene delante.

```bash
docker exec worker python3 load.py
```

Dos copias detrás de `lb`: `answered by: app1 40, app2 40`, unas 16 por segundo, p50 de unos 250 ms. Tras `docker stop app2` y unos segundos, la misma prueba la atiende solo `app1`, con `errors: 0`, aunque algunas peticiones esperan cerca de un segundo mientras nginx aún prueba la copia parada, así que el p99 pasa de un segundo. Con `python3 ctl.py cache on`, las lecturas de la base de datos bajan de 80 a 20 y luego a 0, y un precio cambiado en la base de datos sigue saliendo antiguo desde la caché hasta que vence el TTL. Con `python3 ctl.py queue on`, pedidos que tardaban unos 1.050 ms responden en unos 45 ms, y `docker logs worker` muestra cómo salen los recibos.

## En la plataforma

La plataforma da a cada estudiante su propia copia del laboratorio, en el navegador, con un terminal al lado. El terminal tiene `curl`, así que `curl http://lb/item/3` pide un artículo enseguida, y `docker exec worker python3 load.py` ejecuta el generador de carga.

**Para probarlo:** abre la [página de contenedores](https://mitsurutech.co.uk/container), busca este laboratorio en **Sample labs** y pulsa Start. Necesitas una cuenta gratuita.

**Para ponerlo como tarea a una clase:**

1. En tu módulo, crea una tarea de tipo **Lab** y elige **In a GitHub repository**.
2. Indica `https://github.com/mitsurutech/lab-sysdesign-lab` con la rama `main`. El archivo compose es el predeterminado, `compose.yaml`. Haz antes un fork del repositorio si quieres cambiarlo, por ejemplo para que la base de datos sea más lenta.
3. Publica. Cada copia parte del commit que publicaste, así que un cambio posterior aquí no altera un laboratorio ya asignado.

La [página del manual del laboratorio de diseño de sistemas](https://mitsurutech.co.uk/es/help/lab-sysdesign-lab) y su [guía de laboratorios en contenedor](https://mitsurutech.co.uk/es/help/labs) cubren el resto. La lección básica que lo acompaña es [System Design Basics](https://mitsurutech.co.uk/es/resources/basics/system-design-basics), que se puede leer sin cuenta. ¿Aún sin cuenta de centro? [El primer año es gratis](https://mitsurutech.co.uk/es/pricing) hasta 50 estudiantes, y [registrarse](https://mitsurutech.co.uk/signup) solo pide una dirección de correo.

## En tu propio ordenador

Necesitas Docker con el plugin Compose.

```bash
docker compose -f compose.yaml -f local.yaml up
```

Después, en otro terminal, `docker compose exec worker python3 load.py` ejecuta el generador de carga, y `curl http://127.0.0.1:8080/item/3` pide un artículo al balanceador. `local.yaml` publica el puerto del balanceador solo en `127.0.0.1`, así que solo se alcanza desde tu ordenador. Páralo con `Ctrl-C` y bórralo con `docker compose -f compose.yaml -f local.yaml down -v`.

## Qué no funciona en un laboratorio

El laboratorio no tiene salida a internet, así que no se puede instalar ni descargar nada. **No se guarda nada**: al parar el laboratorio se pierden todos los archivos, así que copia tu trabajo antes. La base de datos y los recibos son lentos a propósito, con esperas fijas, así que los números muestran el efecto de cada cambio y no la velocidad de una tienda real. El comentario al principio de `compose.yaml` explica qué es el laboratorio y qué hay que entregar.

## Comprobar el laboratorio

`test/check.sh` arranca el laboratorio como lo hace el ejecutor de la plataforma con cada servicio (todas las capacidades quitadas, `no-new-privileges`, un límite de procesos, límites de memoria y sin salida a internet) y comprueba lo que imprime cada comando: qué copia respondió, los errores, las lecturas de la base de datos y los precios exactamente, y los tiempos por su forma. Necesita Docker y se ejecuta en cada push: es la insignia de arriba.

```bash
test/check.sh
```

## Licencia

Esta obra está bajo la licencia [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es). Puedes compartirla y adaptarla para aprender y enseñar, si citas a Mitsuru Technologies Ltd, no la usas con fines comerciales y compartes lo que hagas con ella bajo la misma licencia. El texto completo está en el archivo `LICENSE`.

## Acerca de

Hecho por [Mitsuru Technologies](https://mitsurutech.co.uk) para la [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning): Python, Java, Go, Node, SQL y Linux en el navegador para institutos y centros, con laboratorios en contenedor, aplicaciones web desplegadas desde GitHub y cuestionarios que se corrigen solos. Prueba código sin cuenta en el [playground](https://mitsurutech.co.uk/playground).

Más laboratorios: [lab-valkey](https://github.com/mitsurutech/lab-valkey), [lab-kafka](https://github.com/mitsurutech/lab-kafka), [lab-harden-nginx](https://github.com/mitsurutech/lab-harden-nginx), [lab-observability](https://github.com/mitsurutech/lab-observability).
