<?php
/**
 * File: joomla-module/mod_health_news/src/Service/HealthNewsEtlService.php
 * @version 1.0.1
 */

declare(strict_types=1);

namespace INatural\Module\HealthNews\Site\Service;

defined('_JEXEC') or die;

use Joomla\Database\DatabaseInterface;
use Joomla\Registry\Registry;
use RuntimeException;

final class HealthNewsEtlService
{
    public const VERSION = '1.0.1';

    private DatabaseInterface $database;
    private Registry $moduleParams;

    public function __construct(DatabaseInterface $database, Registry $moduleParams)
    {
        $this->database = $database;
        $this->moduleParams = $moduleParams;
    }

    /**
     * Esegue il ciclo completo di estrazione, classificazione remota e caricamento su MySQL.
     *
     * @return array<string, mixed>
     */
    public function synchronizeNews(bool $bypassRemoteCache = false): array
    {
        $apiEndpoint = trim((string) $this->moduleParams->get('api_endpoint', ''));
        if ($apiEndpoint === '') {
            throw new RuntimeException('Parametro api_endpoint non configurato nel modulo mod_health_news.');
        }

        $activeSources = $this->fetchActiveSources();
        if ($activeSources === []) {
            return [
                'status' => 'skipped',
                'service_version' => self::VERSION,
                'message' => 'Nessuna sorgente attiva trovata in #__inatural_health_sources.',
            ];
        }

        $includeKeywords = $this->fetchPublishedJoomlaTags();
        $excludeKeywords = $this->parseCsvKeywords((string) $this->moduleParams->get('exclude_keywords', ''));

        $requestPayload = [
            'feeds' => array_map(
                static fn (array $sourceRow): array => [
                    'source_name' => (string) $sourceRow['source_name'],
                    'feed_url' => (string) $sourceRow['feed_url'],
                ],
                $activeSources
            ),
            'include_keywords' => $includeKeywords,
            'exclude_keywords' => $excludeKeywords,
            'limit' => 150,
            'nocache' => $bypassRemoteCache,
        ];

        $remoteResponse = $this->postJsonToVercel(
            $apiEndpoint,
            trim((string) $this->moduleParams->get('api_token', '')),
            $requestPayload
        );

        $feedStatuses = is_array($remoteResponse['feed_status'] ?? null)
            ? $remoteResponse['feed_status']
            : [];
        $this->updateSourcesDiagnostics($feedStatuses);

        $articles = is_array($remoteResponse['articles'] ?? null)
            ? $remoteResponse['articles']
            : [];
        $insertedCount = $this->insertArticlesIdempotently($articles);

        return [
            'status' => (string) ($remoteResponse['status'] ?? 'ok'),
            'service_version' => self::VERSION,
            'python_api_version' => (string) ($remoteResponse['version'] ?? 'unknown'),
            'tags_sent_count' => count($includeKeywords),
            'sources_queried_count' => count($activeSources),
            'articles_received_count' => count($articles),
            'articles_inserted_count' => $insertedCount,
            'articles_skipped_duplicate_count' => count($articles) - $insertedCount,
            'feed_status' => $feedStatuses,
        ];
    }

    /**
     * Legge i feed attivi dalla tabella #__inatural_health_sources.
     *
     * @return array<int, array<string, mixed>>
     */
    private function fetchActiveSources(): array
    {
        $query = $this->database->getQuery(true)
            ->select([
                $this->database->quoteName('id'),
                $this->database->quoteName('source_name'),
                $this->database->quoteName('feed_url'),
            ])
            ->from($this->database->quoteName('#__inatural_health_sources'))
            ->where($this->database->quoteName('is_active') . ' = 1')
            ->order($this->database->quoteName('id') . ' ASC');

        $this->database->setQuery($query);

        return $this->database->loadAssocList() ?: [];
    }

    /**
     * Estrae le parole chiave dal campo `note` dei tag pubblicati in #__tags
     * (escludendo il nodo ROOT level 0).
     *
     * @return array<int, string>
     */
    private function fetchPublishedJoomlaTags(): array
    {
        $query = $this->database->getQuery(true)
            ->select($this->database->quoteName('note'))
            ->from($this->database->quoteName('#__tags'))
            ->where($this->database->quoteName('published') . ' = 1')
            ->where($this->database->quoteName('level') . ' > 0')
            ->where($this->database->quoteName('note') . ' IS NOT NULL')
            ->where($this->database->quoteName('note') . ' != ' . $this->database->quote(''));

        $this->database->setQuery($query);
        $rawNotes = $this->database->loadColumn() ?: [];

        $keywordsMap = [];
        foreach ($rawNotes as $rawNote) {
            $tokens = preg_split('/[,;\r\n]+/', (string) $rawNote) ?: [];
            foreach ($tokens as $token) {
                $cleaned = trim($token);
                if ($cleaned !== '') {
                    $keywordsMap[mb_strtolower($cleaned)] = $cleaned;
                }
            }
        }

        $keywords = array_values($keywordsMap);
        sort($keywords, SORT_STRING);

        return $keywords;
    }

    /**
     * @return array<int, string>
     */
    private function parseCsvKeywords(string $rawCsv): array
    {
        if (trim($rawCsv) === '') {
            return [];
        }

        $items = array_map('trim', explode(',', $rawCsv));

        return array_values(array_filter($items, static fn (string $value): bool => $value !== ''));
    }

    /**
     * Esegue la richiesta POST verso Vercel forzando IPv4 (vincolo Aruba).
     *
     * @param array<string, mixed> $payload
     * @return array<string, mixed>
     */
    private function postJsonToVercel(string $url, string $apiToken, array $payload): array
    {
        $encodedJson = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($encodedJson === false) {
            throw new RuntimeException('Impossibile serializzare il payload JSON per l\'endpoint Python.');
        }

        $headers = [
            'Content-Type: application/json; charset=utf-8',
            'Accept: application/json',
        ];
        if ($apiToken !== '') {
            $headers[] = 'X-API-Token: ' . $apiToken;
        }

        $curlHandle = curl_init($url);
        if ($curlHandle === false) {
            throw new RuntimeException('Inizializzazione cURL fallita.');
        }

        curl_setopt_array($curlHandle, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => $encodedJson,
            CURLOPT_HTTPHEADER => $headers,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_FOLLOWLOCATION => true,
            CURLOPT_CONNECTTIMEOUT => 8,
            CURLOPT_TIMEOUT => 25,
            CURLOPT_IPRESOLVE => CURL_IPRESOLVE_V4,
        ]);

        $responseBody = curl_exec($curlHandle);
        $curlError = curl_error($curlHandle);
        $httpStatusCode = (int) curl_getinfo($curlHandle, CURLINFO_HTTP_CODE);
        curl_close($curlHandle);

        if ($responseBody === false) {
            throw new RuntimeException('Errore cURL verso Vercel: ' . $curlError);
        }

        $decodedResponse = json_decode((string) $responseBody, true);
        if (!is_array($decodedResponse)) {
            throw new RuntimeException(
                sprintf('Risposta non JSON da Vercel (HTTP %d): %s', $httpStatusCode, substr((string) $responseBody, 0, 200))
            );
        }

        if ($httpStatusCode >= 400) {
            $apiError = (string) ($decodedResponse['error'] ?? $decodedResponse['status'] ?? 'HTTP Error');
            throw new RuntimeException(sprintf('Errore API Python (HTTP %d): %s', $httpStatusCode, $apiError));
        }

        return $decodedResponse;
    }

    /**
     * Aggiorna last_fetched_at e last_error nella tabella #__inatural_health_sources.
     *
     * @param array<int, array<string, mixed>> $feedStatuses
     */
    private function updateSourcesDiagnostics(array $feedStatuses): void
    {
        $nowUtc = gmdate('Y-m-d H:i:s');

        foreach ($feedStatuses as $statusItem) {
            $feedUrl = trim((string) ($statusItem['feed_url'] ?? ''));
            if ($feedUrl === '') {
                continue;
            }

            $errorText = $statusItem['error'] ?? null;
            $query = $this->database->getQuery(true)
                ->update($this->database->quoteName('#__inatural_health_sources'));

            if ($errorText === null || $errorText === '') {
                $query->set([
                    $this->database->quoteName('last_fetched_at') . ' = ' . $this->database->quote($nowUtc),
                    $this->database->quoteName('last_error') . ' = NULL',
                ]);
            } else {
                $truncatedError = mb_substr((string) $errorText, 0, 250);
                $query->set(
                    $this->database->quoteName('last_error') . ' = ' . $this->database->quote($truncatedError)
                );
            }

            $query->where($this->database->quoteName('feed_url') . ' = ' . $this->database->quote($feedUrl));
            $this->database->setQuery($query);
            $this->database->execute();
        }
    }

    /**
     * Inserisce gli articoli in #__inatural_health_news ignorando i duplicati su uq_article_hash.
     *
     * @param array<int, array<string, mixed>> $articles
     */
    private function insertArticlesIdempotently(array $articles): int
    {
        if ($articles === []) {
            return 0;
        }

        $insertedCounter = 0;

        foreach ($articles as $article) {
            $articleHash = trim((string) ($article['article_hash'] ?? ''));
            $source = trim((string) ($article['source'] ?? ''));
            $title = trim((string) ($article['title'] ?? ''));
            $url = trim((string) ($article['url'] ?? ''));
            $publishedAt = trim((string) ($article['published_at'] ?? ''));

            if ($articleHash === '' || $source === '' || $title === '' || $url === '' || $publishedAt === '') {
                continue;
            }

            $summary = isset($article['summary']) && $article['summary'] !== null
                ? $this->database->quote(mb_substr((string) $article['summary'], 0, 500))
                : 'NULL';

            $newsType = ($article['news_type'] ?? 'generale') === 'natural' ? 'natural' : 'generale';

            $matchedKeyword = isset($article['matched_keyword']) && $article['matched_keyword'] !== null
                ? $this->database->quote(mb_substr((string) $article['matched_keyword'], 0, 100))
                : 'NULL';

            $sql = sprintf(
                'INSERT IGNORE INTO %s (%s, %s, %s, %s, %s, %s, %s, %s) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                $this->database->quoteName('#__inatural_health_news'),
                $this->database->quoteName('article_hash'),
                $this->database->quoteName('source'),
                $this->database->quoteName('title'),
                $this->database->quoteName('summary'),
                $this->database->quoteName('url'),
                $this->database->quoteName('published_at'),
                $this->database->quoteName('news_type'),
                $this->database->quoteName('matched_keyword'),
                $this->database->quote($articleHash),
                $this->database->quote(mb_substr($source, 0, 100)),
                $this->database->quote(mb_substr($title, 0, 255)),
                $summary,
                $this->database->quote(mb_substr($url, 0, 512)),
                $this->database->quote($publishedAt),
                $this->database->quote($newsType),
                $matchedKeyword
            );

            $this->database->setQuery($sql);
            $this->database->execute();

            if ($this->database->getAffectedRows() > 0) {
                $insertedCounter++;
            }
        }

        return $insertedCounter;
    }
}
