# GeoIP: официальный источник MaxMind + дополнительные списки (JAN-20, п. 4)

## Что было
Приложение (`core/views.py → ensure_geoip_dbs_up_to_date`) раз в ≥30 дней в фоне качает в
`src/metrics/geolocation/` файлы с **неофициального зеркала** `github.com/P3TERX/GeoLite.mmdb`
(GeoLite2-City/Country/ASN.mmdb) и два списка: `tor_exit_nodes.txt` (check.torproject.org/torbulkexitlist)
и `vpn_datacenter_ipv4.txt` (github.com/X4BNet/lists_vpn, ipv4.txt). Этот встроенный механизм остаётся как запасной.

## Что делает `bte-geoip-update.sh` (systemd-timer, раз в сутки ~03:20 + случайная задержка до 30 мин)
1. **MaxMind** — только если в `/etc/bte-geoip/maxmind.env` вписаны AccountID и LicenseKey: запускает официальный
   `ghcr.io/maxmind/geoipupdate:v7.1` (Docker), скачивает GeoLite2-City/Country/ASN в `/var/lib/bte-geoip`,
   проверяет каждый файл (размер, тип БД и число узлов через `geoip2` в контейнере web) и атомарно (`mv`) кладёт в
   `src/metrics/geolocation/`. Предыдущая версия — в `/var/lib/bte-geoip/prev/`. Без ключа шаг пропускается (rc=0).
2. **Списки Tor и VPN/датацентров** — те же источники, что и раньше; перед заменой проверяются (≥100 / ≥1000 строк, не HTML).
Любая ошибка скачивания/проверки не трогает рабочие файлы. Контейнер перезапускать не нужно: mmdb открываются при запросе,
списки перечитываются по mtime.

## Что нужно от владельца (один раз, бесплатно)
1. Зарегистрировать бесплатный аккаунт GeoLite2: https://www.maxmind.com/en/geolite2/signup (принять EULA).
2. В портале: **Account ID** (число вверху) и **Manage License Keys → Generate new license key**
   (на вопрос «Will this key be used for GeoIP Update?» — **Yes**). Ключ показывается один раз.
3. Передать оба значения администратору сервера (не в чат/репозиторий) или вписать самому на сервере (ниже).
Лимит MaxMind для GeoLite2 — 30 скачиваний/сутки на файл; наш таймер делает 1 проверку в сутки.

## Установка на сервер (после отдельного «да»; пока не выполнялась)
```bash
cd /var/www/janeway/deploy/geoip
sudo install -m 755 bte-geoip-update.sh /usr/local/sbin/
sudo install -m 644 bte-geoip-update.service bte-geoip-update.timer /etc/systemd/system/
sudo install -d -m 700 /etc/bte-geoip
sudo install -m 600 maxmind.env.example /etc/bte-geoip/maxmind.env      # затем вписать значения
sudo systemctl daemon-reload && sudo systemctl enable --now bte-geoip-update.timer
sudo systemctl start bte-geoip-update.service; journalctl -u bte-geoip-update -n 30 --no-pager   # пробный запуск
```
Формат `/etc/bte-geoip/maxmind.env` (владелец root, права 600; **без кавычек и пробелов вокруг `=`**):
```
GEOIPUPDATE_ACCOUNT_ID=123456
GEOIPUPDATE_LICENSE_KEY=xxxxxxxxxxxxxxxx
```
Пока там `CHANGE_ME`, пробный запуск обновит только списки Tor/VPN, а в журнале будет «step skipped».
Имя контейнера по умолчанию `janeway_janeway-web_1`, каталог `/var/www/janeway/src/metrics/geolocation`; при отличии —
`Environment=BTE_WEB_CONTAINER=…`/`BTE_GEO_DIR=…` через `systemctl edit bte-geoip-update.service`.
Нужен доступ сервера к `ghcr.io` (pull образа) и `download.maxmind.com`. Пакет `geoipupdate` вместо Docker не нужен.

## Проверка
`sudo systemctl list-timers bte-geoip-update.timer`; `journalctl -u bte-geoip-update`; `ls -l src/metrics/geolocation/`
(даты mmdb свежие); перезапускать ничего не нужно. Тест скрипта без сервера:
`FIX=<dir с GeoLite2-Country.mmdb и GeoLite2-ASN.mmdb> PY=<python с geoip2> ./test_update.sh` (должно закончиться `ALL OK`).

## Откат
`sudo systemctl disable --now bte-geoip-update.timer` — возвращается встроенное зеркальное обновление.
Предыдущие mmdb: `cp -p /var/lib/bte-geoip/prev/GeoLite2-*.mmdb /var/www/janeway/src/metrics/geolocation/`.
Если ключ скомпрометирован — отозвать в портале MaxMind и сгенерировать новый, заменить значение в `maxmind.env`.
