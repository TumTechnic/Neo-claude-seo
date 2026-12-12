# Neo claude-seo

> **What does "Neo" mean?**  
> **Neo** means **full native Antigravity support** — rebuilt from the ground up for Google Antigravity with native `plugin.json`, native camelCase `hooks.json` (`PreToolUse` & `PostToolUse`), 29 native Antigravity skills, 20 native Antigravity specialist subagents, a cross-platform Python runner (`scripts/neo_seo_run.py`) that works identically on Windows, macOS, and Linux, and zero Claude Code / POSIX-only dependencies.

Universal multi-agent **SEO & GEO/AEO** (Generative Engine Optimization / Agentic Engine Optimization) suite for Google Antigravity, ported and upgraded from [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) (MIT License).

---

## English Documentation

### Key Upgrades Over the Claude Code Original
- **100% Native Antigravity Manifest & Rules**: Root `plugin.json` (disabled by default until enabled in Plugins Manager) and concise `rules/AGENTS.md` enforcing deterministic checks, INP (never FID), SSRF-safe fetching, and untrusted-HTML isolation.
- **Cross-Platform Python Runner (`scripts/neo_seo_run.py`)**: Replaces the POSIX-only shell wrapper with a pure-Python launcher (`python scripts/neo_seo_run.py <script.py> [args...]`) that sets `PYTHONUTF8=1` and `PYTHONPATH=<plugin_root>/scripts` identically on Windows, macOS, and Linux.
- **Zero-Mutation Preflight (`scripts/seo_preflight.py`)**: Run `python scripts/seo_preflight.py --json` to inspect Python version, optional packages (`beautifulsoup4`, `lxml`, `requests`, `playwright`, `openpyxl`, `reportlab`), and all bundled SEO scripts.
- **Native Antigravity Lifecycle Hooks (`hooks.json`)**:
  - `PreToolUse` (`scripts/neo_pretool_guard.py`): Reads Antigravity camelCase `toolCall` payloads, blocks direct access to `.env`, `.shopify-env`, private keys (`.pem`/`.key`), Google/DataForSEO credentials, and `~/.config/claude-seo/*`, and gates risky shell commands (`allow` / `deny` / `force_ask`).
  - `PostToolUse` (`scripts/neo_validate_schema_hook.py`): Automatically validates JSON-LD `<script type="application/ld+json">` blocks and `.jsonld`/`.json` schemas after `write_file`/`edit_file` (flagging malformed JSON, `</script` breakout risks, placeholder text, and deprecated Schema.org types like `HowTo` or `SpecialAnnouncement` on stderr while always returning `{}` on stdout).
- **Native Antigravity Tooling**: All 29 skills and 20 specialist subagents are mapped strictly to Antigravity native tools (`read_file`, `edit_file`, `write_file`, `run_command`, `manage_task`, `search_web`, `ask_question`, `invoke_subagent`), plus built-in `browser` subagent and multimodal `read_file` screenshot inspection.

### Included Skills (29)
| Category | Skills |
|---|---|
| **Orchestration & Audits** | `seo`, `seo-audit`, `seo-page`, `seo-plan`, `seo-drift` |
| **Technical, Schema & Sitemaps** | `seo-technical`, `seo-schema`, `seo-sitemap`, `seo-hreflang`, `seo-images`, `seo-image-gen` |
| **Content, Clusters & SXO** | `seo-content`, `seo-content-brief`, `seo-cluster`, `seo-sxo`, `seo-programmatic`, `seo-competitor-pages`, `seo-flow` |
| **GEO / AI Search & Agentic** | `seo-geo`, `seo-agentic` |
| **Local, Maps & E-Commerce** | `seo-local`, `seo-maps`, `seo-ecommerce`, `seo-shopify` |
| **Analytics, Backlinks & APIs** | `seo-google`, `seo-bing`, `seo-backlinks`, `seo-dataforseo`, `seo-posthog` |

### Included Specialist Subagents (20)
`seo-agentic`, `seo-backlinks`, `seo-cluster`, `seo-content`, `seo-dataforseo`, `seo-drift`, `seo-ecommerce`, `seo-flow`, `seo-geo`, `seo-google`, `seo-image-gen`, `seo-local`, `seo-maps`, `seo-performance`, `seo-posthog`, `seo-schema`, `seo-sitemap`, `seo-sxo`, `seo-technical`, `seo-visual`

### Quick Start & Installation
1. Clone or copy this repository into your Antigravity plugins directory (e.g., `~/.gemini/antigravity/plugins/neo-claude-seo/`).
2. Enable **Neo claude-seo** in Antigravity's Plugins Manager (`"disabled": true` is set by default for safe installation).
3. Verify your local Python environment:
   ```bash
   python scripts/seo_preflight.py --json
   ```
4. Run any deterministic script via the cross-platform runner:
   ```bash
   python scripts/neo_seo_run.py page_checks.py --file path/to/page.html --base-url https://example.com
   ```
5. Ask Antigravity in natural language (no slash commands required), e.g.:
   - *"Run a full multi-agent SEO and GEO/AEO audit on https://example.com"*
   - *"Audit technical SEO, Core Web Vitals (LCP, INP, CLS), and JSON-LD schema on https://example.com"*

### Upstream Credit & License
- Based on [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) — Copyright (c) 2026 agricidaniel.
- Licensed under the **MIT License** (see [LICENSE](LICENSE)).

---

## Документация на русском языке

> **Что означает «Neo»?**  
> **`Neo` означает полную нативную поддержку Antigravity** — плагин полностью переработан под Google Antigravity: нативный `plugin.json`, нативные camelCase-хуки `hooks.json` (`PreToolUse` и `PostToolUse`), 29 нативных навыков (skills), 20 специализированных субагентов, кроссплатформенный Python-раннер (`scripts/neo_seo_run.py`) для Windows, macOS и Linux и полное отсутствие зависимостей от Claude Code или POSIX-оболочек.

Универсальный мультиагентный набор для **SEO и GEO/AEO** (оптимизация под ИИ-поиск и агентский веб) в Google Antigravity, портированный и улучшенный на базе [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) (лицензия MIT).

### Главные улучшения по сравнению с версией для Claude Code
- **100% нативные манифест и правила Antigravity**: корневой `plugin.json` (отключён по умолчанию до включения в Plugins Manager) и компактный `rules/AGENTS.md` с правилами детерминированной проверки, метрикой INP вместо устаревшей FID, защитой от SSRF и изоляцией недоверенного HTML.
- **Кроссплатформенный Python-раннер (`scripts/neo_seo_run.py`)**: заменяет POSIX-скрипт единым Python-загрузчиком (`python scripts/neo_seo_run.py <script.py> [аргументы...]`), автоматически выставляя `PYTHONUTF8=1` и `PYTHONPATH=<plugin_root>/scripts` одинаково на Windows, macOS и Linux.
- **Диагностика окружения (`scripts/seo_preflight.py`)**: команда `python scripts/seo_preflight.py --json` показывает версию Python, наличие опциональных пакетов (`beautifulsoup4`, `lxml`, `requests`, `playwright`, `openpyxl`, `reportlab`) и список доступных SEO-скриптов без изменения системы.
- **Нативные lifecycle-хуки Antigravity (`hooks.json`)**:
  - `PreToolUse` (`scripts/neo_pretool_guard.py`): читает camelCase-пейлоад `toolCall`, блокирует прямой доступ к `.env`, `.shopify-env`, приватным ключам (`.pem`/`.key`), ключам Google/DataForSEO и `~/.config/claude-seo/*`, а также контролирует потенциально опасные shell-команды (`allow` / `deny` / `force_ask`).
  - `PostToolUse` (`scripts/neo_validate_schema_hook.py`): автоматически проверяет JSON-LD блоки `<script type="application/ld+json">` и файлы `.jsonld`/`.json` после `write_file`/`edit_file` (сообщает в stderr о невалидном JSON, рисках `</script`, плейсхолдерах и устаревших типах Schema.org вроде `HowTo` или `SpecialAnnouncement`, при этом всегда возвращает `{}` в stdout и не ломает цикл агента).
- **Нативные инструменты Antigravity**: все 29 навыков и 20 субагентов переведены на нативные инструменты Antigravity (`read_file`, `edit_file`, `write_file`, `run_command`, `manage_task`, `search_web`, `ask_question`, `invoke_subagent`), встроенный субагент `browser` для JS-рендеринга и мультимодальный `read_file` для визуального анализа скриншотов.

### Состав плагина
- **29 навыков (`skills/`)**: `seo`, `seo-audit`, `seo-page`, `seo-technical`, `seo-content`, `seo-content-brief`, `seo-schema`, `seo-sitemap`, `seo-images`, `seo-image-gen`, `seo-geo`, `seo-agentic`, `seo-plan`, `seo-cluster`, `seo-sxo`, `seo-drift`, `seo-ecommerce`, `seo-shopify`, `seo-programmatic`, `seo-competitor-pages`, `seo-flow`, `seo-local`, `seo-maps`, `seo-hreflang`, `seo-google`, `seo-bing`, `seo-backlinks`, `seo-dataforseo`, `seo-posthog`.
- **20 специализированных субагентов (`agents/`)**: `seo-agentic`, `seo-backlinks`, `seo-cluster`, `seo-content`, `seo-dataforseo`, `seo-drift`, `seo-ecommerce`, `seo-flow`, `seo-geo`, `seo-google`, `seo-image-gen`, `seo-local`, `seo-maps`, `seo-performance`, `seo-posthog`, `seo-schema`, `seo-sitemap`, `seo-sxo`, `seo-technical`, `seo-visual`.

### Установка и быстрый старт
1. Склонируйте или скопируйте репозиторий в папку плагинов Antigravity (например, `~/.gemini/antigravity/plugins/neo-claude-seo/`).
2. Включите **Neo claude-seo** в Plugins Manager (по умолчанию в `plugin.json` указано `"disabled": true`).
3. Проверьте окружение:
   ```bash
   python scripts/seo_preflight.py --json
   ```
4. Запускайте любые детерминированные SEO-скрипты через единый раннер:
   ```bash
   python scripts/neo_seo_run.py page_checks.py --file path/to/page.html --base-url https://example.com
   ```
5. Общайтесь с Antigravity на естественном языке (без слэш-команд), например:
   - *«Проведи полный мультиагентный SEO и GEO/AEO аудит сайта https://example.com»*

### Авторство и лицензия
- Основано на [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) — Copyright (c) 2026 agricidaniel.
- Лицензия **MIT** (подробнее в [LICENSE](LICENSE)).
