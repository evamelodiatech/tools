/**
 * @package     Joomla.Site
 * @subpackage  mod_pubmed_feed
 * @author      Eva Melodia
 * @copyright   Copyright (c) 2026 Eva Melodia. All rights reserved.
 * @license     MIT License
 */
<?php
defined('_JEXEC') or die;

use Joomla\CMS\Factory;
use Joomla\CMS\Helper\ModuleHelper;
use Joomla\Component\Fields\Administrator\Helper\FieldsHelper;

$app   = Factory::getApplication();
$input = $app->input;

// Esegui solo nella vista di un singolo articolo
if ($input->getCmd('option') !== 'com_content' || $input->getCmd('view') !== 'article') {
    return;
}

$articleId = $input->getInt('id', 0);
if ($articleId <= 0) {
    return;
}

// 1. Recupera il valore del campo custom 'master-key' dell'articolo corrente
$targetFieldName = trim((string) $params->get('field_name', 'master-key'));
$masterKey       = '';

$contextItem  = (object) ['id' => $articleId];
$customFields = FieldsHelper::getFields('com_content.article', $contextItem, true);

foreach ($customFields as $field) {
    if ($field->name === $targetFieldName) {
        $masterKey = trim((string) ($field->rawvalue ?? $field->value ?? ''));
        break;
    }
}

// Se la master-key non è valorizzata sull'articolo, non renderizzare nulla
if ($masterKey === '') {
    return;
}

// 2. Chiama il microservizio Python su Vercel (IPv4 forzato per compatibilità Aruba)
$baseUrl = rtrim((string) $params->get('api_endpoint', 'https://vercel.app'), '/');
$limit   = (int) $params->get('max_items', 5);
$apiUrl  = $baseUrl . '?key=' . urlencode($masterKey) . '&limit=' . $limit;

$ch = curl_init($apiUrl);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_IPRESOLVE, CURL_IPRESOLVE_V4);
curl_setopt($ch, CURLOPT_TIMEOUT, 12);
$jsonResponse = curl_exec($ch);
curl_close($ch);

$articles = is_string($jsonResponse) ? json_decode($jsonResponse, true) : [];

if (!is_array($articles) || empty($articles) || isset($articles['errore'])) {
    return;
}

// 3. Passa i dati alla View (tmpl/default.php)
require ModuleHelper::getLayoutPath('mod_pubmed_feed', $params->get('layout', 'default'));