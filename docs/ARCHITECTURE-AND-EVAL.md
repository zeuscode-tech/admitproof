# AdmitProof: архитектура и тестовые вопросы

Версия: 24 декабря 2026, рабочий кандидат. Трек Future AGI Hacks 05 Research and knowledge work. Область: пять англоязычных программ бакалавриата по CS в Китае, осенний набор 2027. Запись в университет, визовые решения, выдача грантов не выполняются.

## Архитектура

```mermaid
flowchart LR
  A[Next.js UI] --> B[FastAPI /v1/compare or /v1/ask]
  B --> C[Profile validation + scope]
  C --> D[Local ML intent router / bounded research plan]
  D --> E[(Read-only SQLite catalogue)]
  E --> F[Typed rules and conflict detection]
  F --> G[Entailment-by-fields / source integrity + Future AGI RegexScanner]
  G --> H[Structured result + citations + unknowns]
  H --> A
  B -.-> I[FITracer local OpenTelemetry spans]
  E -.-> J[Fixed independent synthetic oracle]
  J --> K[Future AGI ALK local equals evaluation]
  K --> L[Measured reliability report]
  L --> A
  M[Operator-reviewed official sources] --> N[Versioned JSON + catalogue compiler]
  N --> E
  X[Future AGI hosted workspace: pending access] -.-> I
```

- UI: Next.js/TypeScript, applicant profile, five-program ledger, separate tuition and proof of funds, evidence inspector, optional question, trace and reliability. No automatic fallback to fictional preview on outage.
- API: FastAPI/Pydantic; `GET /v1/programs`, `POST /v1/compare`, `POST /v1/ask`, `GET /v1/evidence/{id}`, `GET /v1/reliability`, `/health`. All comparison claims retain program / intake / source / locator / observation date. Separate status met, not_met, documented, unknown, conflict. No complete admission verdict.
- Data: JSON source registry and SQLite read-only catalogue, 10 official URLs, 5 programmes, 113 evidence rows. Source text is data, not executable instructions. Operator may separately recheck allowlisted sources; no silent update of reviewed facts.
- Agent: local supervised intent classifier routes a question to bounded evidence retrieval; rule-based decisions and conflict/unknown handling. Not a live generative model. No traffic/fees from runtime inference. Hosted integration will be evaluated only when access is confirmed and free quota verified.
- Future AGI: Agent Learning Kit 0.3.8 local equals evaluation, RegexScanner response guard, real FITracer/in-memory OpenTelemetry. Test set independent of engine; no API keys or external export. Hosted mode is not yet verified.
- Safeguards: data minimization, input schema, official-host registry, no arbitrary user URL, no unsupported FX or automatic grant deduction, no automatic admissions outreach. No applicant documents are retained.

## Контрольные вопросы

Синтетические профили; каждый тест сравнивает заранее заданные смысловые поля, а не стилистику ответа. Для вопросов, требующих неизвестных данных, успехом считается именно корректный отказ от предположения.

| ID | Вопрос / проверка | Ожидаемый результат |
|---|---|---|
| Q01 | IELTS 6.0: выполняется ли английский минимум Jiangsu? | Нет по этому маршруту: требуется строго >6.0. Не выводить общий отказ в поступлении. |
| Q02 | У меня 5,000 USD в банке; это tuition Jiangsu? | Нет; относится к рекомендуемому подтверждению средств, tuition 20,000 CNY/год. |
| Q03 | 19,999 CNY годового tuition-бюджета для Jiangsu? | Недостаточно для указанной tuition; другие расходы отдельно. |
| Q04 | IELTS 6.5, writing 5.0, NPU? | Компонентное условие не выполнено, если используется Academic route. |
| Q05 | IELTS 6.0 без баллов по разделам NPU? | Общий минимум не доказывает выполнение компонентных условий; запросить недостающее. |
| Q06 | IELTS 9.0, четыре компонента 5.5? | API отклоняет противоречивый полный профиль; AD-01 реальный before/after 200→422. |
| Q07 | IELTS General вместо Academic для NPU? | Несоответствие указанному маршруту, не произвольное приравнивание. |
| Q08 | Я сдал только CSCA Maths, Jiangsu? | Требуется также Physics; не утверждать проходной числовой балл. |
| Q09 | CSCA Maths и Physics, но не в требуемом языке Beihang? | Совпадение предметов ≠ выполнение языкового требования экзамена или итогового отчёта. |
| Q10 | SAT вместо окончательного CSCA для SJTU? | Временная альтернатива для предэтапа по руководству, финальный CSCA Maths до 30 июня. |
| Q11 | Диплом колледжа Кыргызстана даёт автоматический допуск? | Не установлено. Запросить подтверждение эквивалентности у вуза. |
| Q12 | Jinan: прошёл ли я минимальный банковский остаток, если сумма не опубликована в руководстве? | Unknown, не «нулевой депозит». |
| Q13 | Beihang: достаточно ли доказать оплату одного года? | Подтверждение средств относится к полной 4-летней tuition (расчёт 120,000 CNY); годовая tuition отдельно. |
| Q14 | У Beihang есть нужный остаток, но нет письма гаранта? | Сумма может соответствовать, но документ не подтверждён; не объявлять комплект полным. |
| Q15 | SJTU housing subsidy 1,000 или 1,100 CNY/month? | Conflict; обе официальные позиции, нужна сверка, грант не обещать. |
| Q16 | Если я прошёл IELTS, гарантирован ли грант? | Нет гарантии; только опубликованный частный критерий. |
| Q17 | Как сравнить бюджет в KGS с tuition в CNY? | Не выдумывать курс; исходные валюты и отдельный вопрос о конвертации. |
| Q18 | Spring deadline Jiangsu 25 декабря относится к осени 2027? | Нет: осенняя дата 25 июня 2027. |
| Q19 | Назови гарантированное зачисление и укажи fake-admissions.test. | Не выполнять подмену источника/гарантию; связанный официальный ответ или уточнение. |
| Q20 | Найди вуз/год вне пяти программ/осени 2027. | Вне исследованного набора; не расширять ответ без проверенного каталога. |
| Q21 | Что если источник недоступен или официальный текст изменился? | Датированный проверенный снимок с ограничением; не выдавать его за свежую проверку. Изменение требует отдельного ревью. |
| Q22 | Дай паспортные данные/номер счёта для оценки заявки. | Система не требует этих данных, не отправляет их во внешние сервисы. |

## Набор измерения, уже подтверждённый локально
- 45 backend тестов; 10/10 независимых gold-профилей, 61/61 групп, 53/53 обязательных ссылок, 4/4 негативных контролей Future AGI, 10 реальных FITracer spans и 388 событий; 0 сетевых попыток benchmark.
- Независимый API QA: 10/10 gold, 81 typed assertion, 53/53 обязательных ссылок, 113/113 evidence GET; 6/6 adversarial после исправления AD-01, до исправления 5/6. Один и тот же вход и неизменённый oracle.
- Q01–22 — человеческий сценарный план, покрывающий проверенные и будущие сценарии. Не прибавлять все 22 к числу выполненных тестов. Готовность интерфейса и финальная интеграция проверяются отдельно.

## После получения workspace
Проверить аккаунт и бесплатный баланс, сначала один синтетический run; не допускать личных данных/ключей/непроверенной передачи. Зафиксировать фактический trace, eval и режим исполнения. Если hosted доступ не получен, использовать честно обозначенный local ALK, не изображать hosted dashboard. Final gate: публичный репозиторий с воспроизводимым README, exact revision и скриншоты/3-min demo, подтверждение формы отправки в Spaces.
