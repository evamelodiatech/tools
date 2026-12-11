# mod_health_news (v1.0.0)

Modulo nativo Joomla 5 per l'aggregazione ETL, la classificazione semantica e la curation editoriale della rassegna stampa Salute/Sanità su **INatural.it**.

## Struttura del pacchetto

```text
mod_health_news/
├── mod_health_news.xml                  (1.0.0) -> Manifest di installazione Joomla 5: definisce namespace, file SQL, struttura cartelle e parametri backend (endpoint Vercel, token API, secret cron).
├── services/
│   └── provider.php                     (1.0.0) -> Service Provider DI (Dependency Injection) nativo Joomla 5: registra nel container il Dispatcher del modulo e la HelperFactory per le chiamate com_ajax.
├── src/
│   ├── Dispatcher/
│   │   └── Dispatcher.php               (1.0.0) -> Controller di presentazione frontend: prepara i dati da passare al template tmpl/default.php.
│   ├── Helper/
│   │   └── HealthNewsHelper.php         (1.0.0) -> Entry-point pubblico per com_ajax (runEtlAjax): valida il cron_secret, istanzia HealthNewsEtlService e restituisce il report JSON dell'esecuzione.
│   └── Service/
│       └── HealthNewsEtlService.php     (1.0.0) -> Core business logic ETL disaccoppiata: legge le sorgenti attive da #__inatural_health_sources e le keyword dal campo `note` di #__tags, invia il payload POST a Vercel via cURL IPv4 (CURL_IPRESOLVE_V4), aggiorna la diagnostica dei feed e popola #__inatural_health_news con INSERT IGNORE.
├── tmpl/
│   └── default.php                      (1.0.0) -> Vista HTML frontend del modulo.
├── sql/
│   ├── install.mysql.utf8.sql           (1.0.0) -> DDL idempotente eseguito all'installazione/aggiornamento: crea #__inatural_health_sources e #__inatural_health_news con indici e inserisce i 3 feed RSS iniziali.
│   └── uninstall.mysql.utf8.sql         (1.0.0) -> Script di pulizia eseguito alla disinstallazione del modulo: rimuove le due tabelle dedicate dal database MySQL.
└── language/
    └── it-IT/
        ├── mod_health_news.ini          (1.0.0) -> Etichette e descrizioni in italiano dei parametri mostrati nella configurazione del modulo nel backend di Joomla.
        └── mod_health_news.sys.ini      (1.0.0) -> Nome e descrizione del modulo mostrati nel Gestore Estensioni e nella lista dei moduli installabili di Joomla.
```

## Endpoint di esecuzione ETL (`com_ajax`)

```text
https://inatural.it<CRON_SECRET>
```
