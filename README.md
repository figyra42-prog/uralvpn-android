# UralVPN (`app.uralvpn.next`)

Android-клиент на базе ядра **Xray** для работы с прокси-профилями и подписками.

[English version below](#english)

---

## Основные возможности

* **Протоколы:** VLESS, VMess, Trojan, Shadowsocks, SOCKS, HTTP, WireGuard и Hysteria2.
* **Подписки и импорт:** Xray JSON (Happ, INCY), Clash/Mihomo YAML, sing-box JSON, ссылки и QR-коды; автоматическое и ручное обновление.
* **Маршрутизация:** правила по доменам и IP-адресам, российский пресет, профили Happ/INCY, внешние списки правил (включая MRS и SRS), правила и группы подписок Clash/sing-box.
* **DNS и контроль:** FakeDNS, настройка DNS, прокси по приложениям (Per-App Proxy), проверка задержки и автовыбор сервера «Автопилот».
* **Платформы:** Android 7.0+ и Android TV.

## Скриншоты

<table>
<tr><td align="center"><img src="docs/screenshots/main-dark-lime.jpg" width="200" alt="Главный экран · тёмная тема"><br><sub>Главный экран · тёмная тема</sub></td><td align="center"><img src="docs/screenshots/main-light-lime.jpg" width="200" alt="Главный экран · светлая тема"><br><sub>Главный экран · светлая тема</sub></td><td align="center"><img src="docs/screenshots/main-dark-pink.jpg" width="200" alt="Тёмная розовая тема"><br><sub>Тёмная розовая тема</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/main-light-pink.jpg" width="200" alt="Светлая розовая тема"><br><sub>Светлая розовая тема</sub></td><td align="center"><img src="docs/screenshots/main-dark-olive.jpg" width="200" alt="Тёмная оливковая тема"><br><sub>Тёмная оливковая тема</sub></td><td align="center"><img src="docs/screenshots/main-light-beige.jpg" width="200" alt="Светлая бежевая тема"><br><sub>Светлая бежевая тема</sub></td></tr>
</table>

<table>
<tr><td align="center"><img src="docs/screenshots/menu.jpg" width="200" alt="Меню"><br><sub>Меню</sub></td><td align="center"><img src="docs/screenshots/settings-vpn.jpg" width="200" alt="Настройки VPN"><br><sub>Настройки VPN</sub></td><td align="center"><img src="docs/screenshots/settings-ui.jpg" width="200" alt="Интерфейс и уведомления"><br><sub>Интерфейс и уведомления</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/routing.jpg" width="200" alt="Маршрутизация"><br><sub>Маршрутизация</sub></td><td align="center"><img src="docs/screenshots/routing-rules-1.jpg" width="200" alt="Правила маршрутизации"><br><sub>Правила маршрутизации</sub></td><td align="center"><img src="docs/screenshots/routing-rules-2.jpg" width="200" alt="Правила маршрутизации"><br><sub>Правила маршрутизации</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/service-check.jpg" width="200" alt="Проверка сервисов"><br><sub>Проверка сервисов</sub></td><td align="center"><img src="docs/screenshots/per-app-proxy.jpg" width="200" alt="Прокси по приложениям"><br><sub>Прокси по приложениям</sub></td><td align="center"><img src="docs/screenshots/per-app-proxy-list.jpg" width="200" alt="Прокси по приложениям"><br><sub>Прокси по приложениям</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/smart-select.jpg" width="200" alt="Умный выбор"><br><sub>Умный выбор</sub></td><td align="center"><img src="docs/screenshots/smart-select-locations.jpg" width="200" alt="Умный выбор · локации"><br><sub>Умный выбор · локации</sub></td><td></td></tr>
</table>

## Скачать и обсудить

* **GitHub Releases:** [последний стабильный релиз](https://github.com/figyra42-prog/uralvpn-android/releases/latest) — `UralVPN-universal.apk` или `UralVPN-arm64-v8a.apk`.
* **Appteka:** [UralVPN](https://appteka.store/app/cd5r348252) — стороннее зеркало APK.
* **Обсуждение:** [4PDA](https://4pda.to/forum/index.php?showtopic=1131214) | [DimonVideo (после авторизации)](https://dimonvideo.ru/uploader/506110)

Автоматические архивы **Source code** на странице релиза не содержат исходный код опубликованной сборки UralVPN на Xray.

## Исходный проект SFA

Репозиторий унаследован от SFA (sing-box for Android). [Документация SFA](https://sing-box.sagernet.org/installation/clients/sfa/) относится к исходному проекту, а не к текущему UralVPN.

---

<a name="english"></a>
## About UralVPN (English)

**UralVPN** (`app.uralvpn.next`) is an Android **Xray client** for proxy profiles and subscriptions.

### Key Features
* **Protocols:** VLESS, VMess, Trojan, Shadowsocks, SOCKS, HTTP, WireGuard and Hysteria2.
* **Subscriptions & Import:** Xray JSON (Happ, INCY), Clash/Mihomo YAML, sing-box JSON, URI links and QR codes; automatic and manual updates.
* **Routing:** domain/IP rules, Russia preset, Happ/INCY profiles, external rule lists (including MRS and SRS), Clash/sing-box subscription rules and groups.
* **DNS & Control:** FakeDNS, DNS settings, Per-App Proxy, latency testing and Autopilot server selection.
* **Platforms:** Android 7.0+ and Android TV.

### Screenshots

<table>
<tr><td align="center"><img src="docs/screenshots/main-dark-lime.jpg" width="200" alt="Main screen, dark theme"><br><sub>Main screen, dark theme</sub></td><td align="center"><img src="docs/screenshots/main-light-lime.jpg" width="200" alt="Main screen, light theme"><br><sub>Main screen, light theme</sub></td><td align="center"><img src="docs/screenshots/main-dark-pink.jpg" width="200" alt="Dark pink theme"><br><sub>Dark pink theme</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/main-light-pink.jpg" width="200" alt="Light pink theme"><br><sub>Light pink theme</sub></td><td align="center"><img src="docs/screenshots/main-dark-olive.jpg" width="200" alt="Dark olive theme"><br><sub>Dark olive theme</sub></td><td align="center"><img src="docs/screenshots/main-light-beige.jpg" width="200" alt="Light beige theme"><br><sub>Light beige theme</sub></td></tr>
</table>

<table>
<tr><td align="center"><img src="docs/screenshots/menu.jpg" width="200" alt="Menu"><br><sub>Menu</sub></td><td align="center"><img src="docs/screenshots/settings-vpn.jpg" width="200" alt="VPN settings"><br><sub>VPN settings</sub></td><td align="center"><img src="docs/screenshots/settings-ui.jpg" width="200" alt="Interface and notifications"><br><sub>Interface and notifications</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/routing.jpg" width="200" alt="Routing"><br><sub>Routing</sub></td><td align="center"><img src="docs/screenshots/routing-rules-1.jpg" width="200" alt="Routing rules"><br><sub>Routing rules</sub></td><td align="center"><img src="docs/screenshots/routing-rules-2.jpg" width="200" alt="Routing rules"><br><sub>Routing rules</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/service-check.jpg" width="200" alt="Service check"><br><sub>Service check</sub></td><td align="center"><img src="docs/screenshots/per-app-proxy.jpg" width="200" alt="Per-app proxy"><br><sub>Per-app proxy</sub></td><td align="center"><img src="docs/screenshots/per-app-proxy-list.jpg" width="200" alt="Per-app proxy"><br><sub>Per-app proxy</sub></td></tr>
<tr><td align="center"><img src="docs/screenshots/smart-select.jpg" width="200" alt="Smart selection"><br><sub>Smart selection</sub></td><td align="center"><img src="docs/screenshots/smart-select-locations.jpg" width="200" alt="Smart selection · locations"><br><sub>Smart selection · locations</sub></td><td></td></tr>
</table>

### Download
* **GitHub Releases:** [latest stable release](https://github.com/figyra42-prog/uralvpn-android/releases/latest)
* **Appteka:** [UralVPN](https://appteka.store/app/cd5r348252) — third-party APK mirror.

## License

```
Copyright (C) 2022 by nekohasekai <contact-sagernet@sekai.icu>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.

In addition, no derivative work may use the name or imply association
with this application without prior consent.
```

Under the license, that forks of the app are not allowed to be listed on F-Droid or other app stores
under the original name.
