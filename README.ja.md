# Docker Compose で学ぶシステム設計ラボ：ロードバランサー、キャッシュ、キューを負荷をかけて測る

[English](README.md) | [Français](README.fr.md) | [Español](README.es.md) | [日本語](README.ja.md) | [Deutsch](README.de.md)

[![check](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml/badge.svg)](https://github.com/mitsurutech/lab-sysdesign-lab/actions/workflows/check.yml)

[MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning) の授業用ラボです。このプラットフォームでは、学校や大学が生徒ひとりひとりに、ブラウザで使えるデータベース、コンテナ、ターミナルを用意できます。このラボでは、システム設計を測りながら学びます。小さなショップのバックエンドで、Web サービスの2つのコピーの前にロードバランサーの nginx があり、わざと遅くしたデータベース、Valkey のキャッシュ、ワーカーつきのキュー、そして毎秒のリクエスト数、p50・p95・p99 のレイテンシー、エラー数を表示する負荷生成ツールがあります。生徒はコピーを増やし、1つを止め、キャッシュを有効にし、遅い処理をキューに移して、それぞれの変更で数字がどう変わるかを見ます。

`docker-compose` のファイルは `compose.yaml` の1つだけで、自分のパソコンでもプラットフォームでも同じように動きます。プラットフォームでは、生徒それぞれがインターネットに出られない自分専用のコピーを使います。起動時にダウンロードするのは、バージョンを固定した3つのイメージだけです。

## 中身

3つの公式イメージ（`nginx:1.27.5-alpine`、`python:3.12.15-alpine`、`valkey/valkey:8.1.10-alpine`）から6つのサービスを動かし、メモリは合計 352 MB です。エントリーポイントが、決まったテキストから Python の標準ライブラリだけでファイルを書き出します。`src/` には読むための同じファイルがあり、`test/check.sh` が一致を確かめます。

- `lb`：nginx。リクエストを `app1` と `app2` に順番に送ります（ラウンドロビン）。2秒ごとに各コピーの名前を引き直すので、起動したコピーは新しいアドレスでも戻ります。止めたコピーは外れません。nginx は最後のアドレスを覚えていて数秒ごとに試し直し、そのたびに1秒待ってからリクエストをもう一方のコピーに送ります。
- `app1` と `app2`：`app.py` の2つのコピー。一度に1つのリクエストに答え、1件に 20 ms かけ、どのコピーが答えたかを返します。
- `db`：`db.py`。20 個の商品があり、読み取りのたびに 100 ms 待つデータベースです。
- `cache`：Valkey。TTL（有効期間）つきのキャッシュアサイドの読み取りと、キューに使います。
- `worker`：キューから注文ごとの注文確認メールを送り（1通 500 ms）、負荷生成ツールの `load.py` と、キャッシュ、TTL、キューを切り替える `ctl.py` を持っています。

## 何が見られるか

1台のマシンで測った値です。数字は実行ごとに少し変わります。

```bash
docker exec worker python3 load.py --to http://app1:8000
```

コピー1つ：80 件のリクエストを4件ずつ送ると、毎秒約 8 件、p50 は約 500 ms です。どのリクエストも前のリクエストを待つからです。

```bash
docker exec worker python3 load.py
```

`lb` の後ろにコピー2つ：`answered by: app1 40, app2 40`、毎秒約 16 件、p50 は約 250 ms です。`docker stop app2` のあと数秒待つと、同じ実行に `app1` だけが `errors: 0` で答えます。ただし nginx が止まったコピーをまだ試すため、いくつかのリクエストは約1秒待ち、p99 は1秒を超えます。`python3 ctl.py cache on` にすると、データベースの読み取りは 80 回から 20 回、さらに 0 回に減り、データベースで変えた価格も TTL が切れるまではキャッシュから古い価格で返ります。`python3 ctl.py queue on` にすると、約 1,050 ms かかっていた注文が約 45 ms で返り、`docker logs worker` で注文確認メールが送られていく様子がわかります。

## プラットフォームで使う

プラットフォームでは、生徒それぞれがブラウザで自分のラボのコピーを使え、横にターミナルがあります。ターミナルには `curl` があるので、`curl http://lb/item/3` ですぐに商品を取り出せ、`docker exec worker python3 load.py` で負荷生成ツールを動かせます。

**試すには：** [コンテナのページ](https://mitsurutech.co.uk/container) を開き、**Sample labs** でこのラボを探して Start を押します。無料アカウントが必要です。

**クラスの課題にするには：**

1. モジュールで **Lab** タイプのタスクを作り、**In a GitHub repository** を選びます。
2. `https://github.com/mitsurutech/lab-sysdesign-lab` とブランチ `main` を指定します。compose ファイルは既定の `compose.yaml` です。変更したい場合、たとえばデータベースをもっと遅くしたい場合は、先にリポジトリをフォークしてください。
3. 公開します。どのコピーも公開したコミットから始まるので、あとでここが変わっても、出した課題のラボは変わりません。

詳しくはマニュアルの [システム設計ラボのページ](https://mitsurutech.co.uk/ja/help/lab-sysdesign-lab) と [コンテナラボのガイド](https://mitsurutech.co.uk/ja/help/labs) をご覧ください。対応する基本レッスンは [System Design Basics](https://mitsurutech.co.uk/ja/resources/basics/system-design-basics) で、アカウントなしで読めます。学校のアカウントがまだなら、[最初の1年は生徒50人まで無料](https://mitsurutech.co.uk/ja/pricing) で、[登録](https://mitsurutech.co.uk/signup) にはメールアドレスだけが必要です。

## 自分のパソコンで動かす

Compose プラグインつきの Docker が必要です。

```bash
docker compose -f compose.yaml -f local.yaml up
```

別のターミナルで `docker compose exec worker python3 load.py` を実行すると負荷生成ツールが動き、`curl http://127.0.0.1:8080/item/3` でロードバランサーから商品を取り出せます。`local.yaml` はロードバランサーのポートを `127.0.0.1` にだけ公開するので、自分のパソコン以外からは届きません。`Ctrl-C` で止め、`docker compose -f compose.yaml -f local.yaml down -v` で削除します。

## ラボでできないこと

ラボはインターネットに出られないので、何もインストールやダウンロードはできません。**何も保存されません**。ラボを止めるとファイルはすべて消えるので、止める前に作業をコピーしてください。データベースと注文確認メールは決まった待ち時間でわざと遅くしてあるので、数字が示すのは変更ごとの効果で、本物のショップの速さではありません。`compose.yaml` の先頭のコメントに、このラボが何で、何を提出するかを書いてあります。

## ラボの確認

`test/check.sh` は、プラットフォームの実行環境がすべてのサービスにするのと同じ制限（すべてのケーパビリティを外し、`no-new-privileges`、プロセス数とメモリの上限、インターネットなし）でラボを起動し、各コマンドの出力を確かめます。どのコピーが答えたか、エラー、データベースの読み取り回数、価格は正確に、時間は傾向で確かめます。Docker が必要で、push のたびに実行されます。上のバッジがその結果です。

```bash
test/check.sh
```

## ライセンス

この作品は [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ja) のもとで提供されています。Mitsuru Technologies Ltd の名前を示し、営利目的で使わず、作ったものを同じライセンスで共有するなら、学習と授業のために共有・改変できます。全文は `LICENSE` ファイルにあります。

## このラボについて

[Mitsuru Technologies](https://mitsurutech.co.uk) が [MitsuruTech Learning Platform](https://mitsurutech.co.uk/learning) のために作りました。学校向けに Python、Java、Go、Node、SQL、Linux をブラウザで使え、コンテナラボ、GitHub からデプロイする Web アプリ、自動採点のクイズを備えています。アカウントなしでも [プレイグラウンド](https://mitsurutech.co.uk/playground) でコードを試せます。

ほかのラボ：[lab-valkey](https://github.com/mitsurutech/lab-valkey)、[lab-kafka](https://github.com/mitsurutech/lab-kafka)、[lab-harden-nginx](https://github.com/mitsurutech/lab-harden-nginx)、[lab-observability](https://github.com/mitsurutech/lab-observability)。
